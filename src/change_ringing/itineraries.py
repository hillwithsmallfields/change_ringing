#!/usr/bin/env python3

"""Program to assemble ringing tour itineraries."""

import argparse
import collections
import csv
import glob
import os

PREAMBLE = """\\documentclass[11pt,a4paper]{article}
\\usepackage[margin=2cm]{geometry}
\\usepackage{array}
\\usepackage{parskip}

\\pagestyle{empty}
\\setlength{\\parindent}{0pt}

\\begin{document}

{\\Large\\bfseries %s}

"""

TOWER_TABLE_PREAMBLE = """
\\begin{tabular}{@{} p{1.5cm} p{1.5cm} p{1cm} p{2cm} p{7.5cm} @{}}
"""

TOWER_TABLE_HEAD = """
\\hline
\\textbf{Start} & \\textbf{End} & \\textbf{Bells} \\textbf{Weight} \\textbf{Tower} \\\\
\\hline
"""

TOWER_TABLE_FOOT = """\\hline
"""

TOWER_TABLE_POSTAMBLE = """\\end{tabular}
"""

PUB_TABLE_PREAMBLE = """
\\begin{tabular}{@{} p{1.5cm} p{5cm} p{15cm} @{}}
"""

PUB_TABLE_POSTAMBLE = """\\end{tabular}
"""

AMENITY_TABLE_PREAMBLE = """
\\begingroup\\small
\\begin{tabular}{@{} l l l l @{}}
"""

AMENITY_TABLE_POSTAMBLE = """\\end{tabular}
\\endgroup
"""

def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--towers", "-t",
        default="~/Sync/ringing/GW2027/all-towers.csv",
        help="""The name of the CSV file containing the tower definitions.

        This should include these columns:

        - the one named with --tower-id-column, by default 'Name with dedication'
        - Bells
        - Weight
        - Day which is matched against the day names given with --days
        - Session which should be 'morning', 'afternoon', or 'evening'
        - Sequence
        """)
    parser.add_argument(
        "--tower-id-column", "-i",
        default="Name with dedication",
        help="""The name of the column in the towers file giving the name of the tower.""")
    parser.add_argument(
        "--days",
        default="Friday, Saturday, Sunday, Monday, Tuesday, Wednesday",
        help="""Comma-separated list of days in order.  Spaces are stripped.""")
    parser.add_argument(
        "--label",
        nargs=2,
        action='append',
        help="""Label for a day.  Takes two arguments (the day and the label),
        and may be repeated.""")
    parser.add_argument(
        "--pubs", "-p",
        default="~/ringing/pubs.csv",
        help="""The name of the CSV file containing the eating place definitions.""")
    parser.add_argument(
        "--day-notes", "-d",
        default="~/ringing/day-notes/*.txt",
        help="""A glob expression (wildcard) defining where notes for each day are found.""")
    parser.add_argument(
        "--title", "-T",
        default="Ringing tour",
        help="""The title to put on the output pages.""")
    parser.add_argument(
        "--amenities",
        default="~/ringing/amenities.csv",
        help="""The name of an amenities file to incorporate in the output.""")
    parser.add_argument(
        "--latex", "-l",
        default="itineraries.tex",
        help="""The name of the LaTeX file to write.""")
    parser.add_argument(
        "--html", "-w",
        help="""The name of the HTML file to write.""")
    return vars(parser.parse_args())

def session_to_LaTeX(
        stream,
        session_data,
        session,
        ruled=False,
        tower_id_column='Name with dedication'):
    if session_data:
        stream.write(TOWER_TABLE_PREAMBLE)
        if ruled:
            stream.write(TOWER_TABLE_HEAD)
        for tower in sorted(session_data[session], key=lambda tower: tower['Sequence']):
            stream.write(f"{tower['Start time']} & {tower['End time']} & {tower['Bells']} & {tower['Weight']} & {tower[tower_id_column]} \\\\\n")
        if ruled:
            stream.write(TOWER_TABLE_FOOT)
        stream.write(TOWER_TABLE_POSTAMBLE)

def lunch_to_LaTeX(stream, todays_pubs):
    if todays_pubs:
        stream.write(PUB_TABLE_PREAMBLE)
        lunch_intro = "Lunch:"
        for pub in todays_pubs:
            annotation = pub.get('Annotation')
            if annotation:
                annotation = f"({annotation})"
            stream.write(f"{lunch_intro} & {pub['Name']} & {annotation} \\\\\n")
            lunch_intro = ""
        stream.write(PUB_TABLE_POSTAMBLE)

def notes_to_LaTeX(stream, notes):
    if notes:
        stream.write("\n" + "\n\n".join(notes) + "\n\n")

def day_to_LaTeX(stream,
                 day_name,
                 day_label,
                 towers_by_session,
                 pubs_for_today,
                 notes_for_today,
                 lunch_in_middle=True,
                 notes_at_top=False,
                 tower_id_column='Name with dedication'):
    stream.write("\\section*{%s: %s}" % (day_name, day_label))
    if notes_at_top:
        notes_to_LaTeX(stream, notes_for_today)
    session_to_LaTeX(stream, towers_by_session, "morning", tower_id_column=tower_id_column)
    if lunch_in_middle:
        lunch_to_LaTeX(stream, pubs_for_today)
    session_to_LaTeX(stream, towers_by_session, "afternoon", tower_id_column=tower_id_column)
    session_to_LaTeX(stream, towers_by_session, "evening", tower_id_column=tower_id_column)
    if not lunch_in_middle:
        lunch_to_LaTeX(stream, pubs_for_today)
    if not notes_at_top:
        notes_to_LaTeX(stream, notes_for_today)

def output_LaTeX(latex_file,
                 title,
                 days,
                 towers_by_day,
                 pubs,
                 day_notes,
                 amenities=None,
                 lunch_in_middle=True,
                 notes_at_top=False,
                 day_labels={},
                 tower_id_column='Name with dedication'):
    with open(latex_file, 'w') as texstream:
        texstream.write(PREAMBLE % title)
        for day_name in days:
            day_to_LaTeX(texstream,
                         day_name, day_labels.get(day_name, ""),
                         towers_by_day[day_name], pubs.get(day_name, []), day_notes.get(day_name, ""))
        if amenities:
            texstream.write("\\section*{Local amenities}")
            texstream.write(AMENITY_TABLE_PREAMBLE)
            for amenity in amenities:
                serving = amenity.get('Serving food') or amenity.get('Open') or ""
                texstream.write("\\textbf{%s} & %s & %s & %s \\\\\n" % (amenity['Amenity'], amenity['Location'], amenity.get('Telephone', ""), serving))
            texstream.write(AMENITY_TABLE_POSTAMBLE)
        texstream.write("\\end{document}\n")

def assemble_itineraries(title,
                         towers,
                         pubs,
                         days,
                         label,
                         day_notes,
                         amenities,
                         latex,
                         html,
                         tower_id_column='Name with dedication'):
    label = dict(label)
    towers_by_day = collections.defaultdict(lambda: collections.defaultdict(list))
    for tower in csv.DictReader(open(os.path.expanduser(towers))):
        if (day := tower["Day"]):
            towers_by_day[day][tower["Session"]].append(tower)
    pub_data = collections.defaultdict(list)
    for pub in csv.DictReader(open(os.path.expanduser(pubs))):
        if (day := pub["Day"]):
            pub_data[day].append(pub)
    day_notes_data = {os.path.basename(filename).split(".")[0]: [paragraph.replace("\n", " ").strip()
                                                                 for paragraph in open(filename).read().split("\n\n")]
                      for filename in glob.glob(os.path.expanduser(day_notes))}
    amenities = os.path.expanduser(amenities)
    if os.path.exists(amenities):
        amenity_data = list(csv.DictReader(open(amenities)))
    day_names = [d.strip() for d in days.split(',')]
    output_LaTeX(latex, title,
                 day_names, towers_by_day, pub_data, day_notes_data,
                 day_labels = label,
                 amenities=amenity_data, tower_id_column=tower_id_column)
    os.system(f"pdflatex {latex}")

if __name__ == "__main__":
    assemble_itineraries(**get_args())
