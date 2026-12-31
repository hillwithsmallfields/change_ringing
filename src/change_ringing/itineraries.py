#!/usr/bin/env python3

"""Program to assemble ringing tour itineraries."""

import argparse
import collections
import csv
import datetime
import glob
import os

from expressionive.expressionive import htmltags as T
from expressionive import exprpages
from icalendar import Calendar, Event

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
\\hlinetime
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

def expand_filename(filename):
    return os.path.expanduser(os.path.expandvars(filename))

def read_paragraphs(filename):
    return [paragraph.replace("\n", " ").strip()
            for paragraph in open(filename).read().split("\n\n")]

def filter_pubs(pubs, mealtime):
    return [pub for pub in pubs if pub['Meal'] == mealtime]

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
        - Session which should be 'morning', 'afternoon', 'evening', 'peal', or 'quarter'
        - Sequence which is used to sort the towers in a session into their time order
                   as start times may not have been filled in while developing the tour
        - Start time as HH:MM
        - End time as HH:MM
        """)
    parser.add_argument(
        "--tower-id-column", "-i",
        default="Name with dedication",
        help="""The name of the column in the towers file giving the name of the tower.""")
    parser.add_argument(
        "--first-day",
        help="""The first day of the tour, as an ISOdate.""")
    parser.add_argument(
        "--days",
        default="Friday, Saturday, Sunday, Monday, Tuesday, Wednesday",
        help="""Comma-separated list of days in order.  Spaces are stripped.

        Alternatively, it may be an integer number of days, for use wth --first-day.""")
    parser.add_argument(
        "--date-format",
        default="%A",
        help="""The date format to use (see strftime in the python datetime.date documentation).""")
    parser.add_argument(
        "--label",
        nargs=2,
        action='append',
        help="""Label for a day.  Takes two arguments (the day and the label),
        and may be repeated.""")
    parser.add_argument(
        "--pubs", "-p",
        help="""The name of the CSV file containing the eating place definitions.""")
    parser.add_argument(
        "--day-notes", "-d",
        help="""A glob expression (wildcard) defining where notes for each day are found.
        The files in here should use the same date format as --days, --first-day etc.""")
    parser.add_argument(
        "--introduction",
        help="""The name of a file containing text to put just after the title in the
        LaTeX/PDF and HTML output.""")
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
        "--icalendar",
        help="""The name of a file to write the itinerary to as in icalendar format.

        If you use this option, you must use ISOdates for the days, either in a
        comma-separated list for --days or with the start date in --first-day and
        a number of days in --days.""")
    parser.add_argument(
        "--html", "-w",
        help="""The name of the HTML file to write.""")
    parser.add_argument(
        "--style",
    )
    return vars(parser.parse_args())

def session_to_LaTeX(
        stream,
        session_data,
        session,
        ruled=False,
        tower_id_column='Name with dedication',
        heading=None):
    if session_data[session]:
        if heading:
            stream.write("\\subsection*{%s}\n" % heading)
        stream.write(TOWER_TABLE_PREAMBLE)
        if ruled:
            stream.write(TOWER_TABLE_HEAD)
        for tower in sorted(session_data[session], key=lambda tower: tower['Sequence']):
            stream.write(f"{tower['Start time']} & {tower['End time']} & {tower['Bells']} & {tower['Weight']} & {tower[tower_id_column]} \\\\\n")
        if ruled:
            stream.write(TOWER_TABLE_FOOT)
        stream.write(TOWER_TABLE_POSTAMBLE)

def meal_to_LaTeX(stream, todays_pubs, meal_label="Lunch"):
    if todays_pubs:
        stream.write(PUB_TABLE_PREAMBLE)
        lunch_intro = meal_label
        for pub in todays_pubs:
            annotation = pub.get('Annotation')
            stream.write(f"{lunch_intro} & {pub['Name']} & {annotation} \\\\\n")
            lunch_intro = ""
        stream.write(PUB_TABLE_POSTAMBLE)

def notes_to_LaTeX(stream, notes):
    if notes:
        stream.write("\n" + "\n\n".join(notes) + "\n\n")

def day_to_LaTeX(stream,
                 day_name,
                 date_format,
                 day_label,
                 towers_by_session,
                 pubs_for_today,
                 notes_for_today,
                 meals_inline=True,
                 notes_at_top=False,
                 tower_id_column='Name with dedication'):
    stream.write("\\section*{%s: %s}" % (datetime.date.fromisoformat(day_name).strftime(date_format), day_label))
    if notes_at_top:
        notes_to_LaTeX(stream, notes_for_today)
    session_to_LaTeX(stream, towers_by_session, "morning", tower_id_column=tower_id_column)
    if meals_inline:
        meal_to_LaTeX(stream, filter_pubs(pubs_for_today, 'Lunch'), "Lunch")
    session_to_LaTeX(stream, towers_by_session, "afternoon", tower_id_column=tower_id_column)
    if meals_inline:
        meal_to_LaTeX(stream, filter_pubs(pubs_for_today, 'Supper'), "Supper")
    session_to_LaTeX(stream, towers_by_session, "evening", tower_id_column=tower_id_column)
    if not meals_inline:
        meal_to_LaTeX(stream, filter_pubs(pubs_for_today, 'Lunch'), "Lunch")
    if not meals_inline:
        meal_to_LaTeX(stream, filter_pubs(pubs_for_today, 'Supper'), "Supper")
    session_to_LaTeX(stream, towers_by_session, "peal", tower_id_column=tower_id_column, heading="Peals")
    session_to_LaTeX(stream, towers_by_session, "quarter", tower_id_column=tower_id_column, heading="Quarters")
    if not notes_at_top:
        notes_to_LaTeX(stream, notes_for_today)

def output_LaTeX(latex_file,
                 title,
                 days,
                 date_format,
                 towers_by_day,
                 pubs=None,
                 day_notes=None,
                 introduction=None,
                 amenities=None,
                 meals_inline=True,
                 notes_at_top=False,
                 day_labels={},
                 tower_id_column='Name with dedication'):
    with open(latex_file, 'w') as texstream:
        texstream.write(PREAMBLE % title)
        if introduction:
            texstream.write("\n\n" + "\n\n".join(introduction) + "\n\n")
        for day_name in days:
            day_to_LaTeX(texstream,
                         day_name, date_format, day_labels.get(day_name, ""),
                         towers_by_day[day_name],
                         pubs.get(day_name, []) if pubs else [],
                         day_notes.get(day_name, "") if day_notes else "",
                         meals_inline=meals_inline,
                         notes_at_top=notes_at_top)
        if amenities:
            texstream.write("\\section*{Local amenities}")
            texstream.write(AMENITY_TABLE_PREAMBLE)
            for amenity in amenities:
                serving = amenity.get('Serving food') or amenity.get('Open') or ""
                texstream.write("\\textbf{%s} & %s & %s & %s \\\\\n" % (amenity['Amenity'], amenity['Location'], amenity.get('Telephone', ""), serving))
            texstream.write(AMENITY_TABLE_POSTAMBLE)
        texstream.write("\\end{document}\n")

def session_to_html(session_data,
                    session,
                    ruled=False,
                    heading=None,
                    tower_id_column='Name with dedication'):

    def linked(tower):
        name = tower[tower_id_column]
        doved = tower["Dove ID"]
        return T.a(href=f"https://dove.cccbr.org.uk/tower/{doved}")[name] if doved else name

    this_session_towers = session_data[session]
    return ([T.h3[heading] if heading else [],
             T.table(class_='session')[[[T.tr[T.td(class_='start_time time')[tower['Start time']],
                                              T.td(class_='end_time time')[tower['End time']],
                                              T.td(class_='bells')[tower['Bells']],
                                              T.td(class_='weight')[tower['Weight']],
                                              T.td(class_='tower_name')[linked(tower)],
                                              T.td(class_='osm')[T.a(href=f"https://www.openstreetmap.org/#map=18/{tower['Latitude']}/{tower['Longitude']}")["Map"]],
                                              ]
                                         for tower in sorted(this_session_towers, key=lambda tower: tower['Sequence'])]]]]
            if this_session_towers
            else [])

def meal_to_html(todays_pubs, meal_label="Lunch"):
    def linked(pub):
        url = pub.get('URL')
        name = pub['Name']
        return T.a(href=url)[name] if url else name
    return (T.table(class_='pubs')[[[T.tr[(T.td(class_='meal_label', rowspan=len(todays_pubs))[meal_label]
                                           if i == 0 else []
                                           ),
                                          T.td(class_='pub_name')[linked(pub)],
                                          T.td(class_='annotation')[pub['Annotation']]]]
                                    for i, pub in enumerate(todays_pubs)]]
            if todays_pubs
            else [])

def notes_to_html(notes):
    return [[T.p[note] for note in notes]]

def amenities_to_html(amenities):
    def linked(amenity):
        name = amenity['Amenity']
        url = amenity['Website']
        return T.a(href=url)[name] if url else name
    return (T.div(class_='amenities_table')[
        T.h2["Local amenities"],
        T.table(class_='amenities')[
        [T.tr[T.th(class_='amenity_name')[linked(amenity)],
              T.td[amenity['Location']],
              T.td[amenity['Telephone']],
              T.td[amenity['Serving food'] or amenity['Open']]]
         for amenity in amenities]]]
            if amenities
            else [])

def day_to_html(day_name,
                day_label,
                towers_by_session,
                pubs_for_today,
                notes_for_today,
                meals_inline=True,
                notes_at_top=False,
                tower_id_column='Name with dedication'):
    return [
        notes_to_html(notes_for_today) if notes_at_top else [],
        session_to_html(towers_by_session, "morning", tower_id_column=tower_id_column),
        meal_to_html(filter_pubs(pubs_for_today, "Lunch"), "Lunch") if meals_inline else [],
        session_to_html(towers_by_session, "afternoon", tower_id_column=tower_id_column),
        meal_to_html(filter_pubs(pubs_for_today, "Supper"), "Supper") if meals_inline else [],
        session_to_html(towers_by_session, "evening", tower_id_column=tower_id_column),
        session_to_html(towers_by_session, "peal", heading="Peals", tower_id_column=tower_id_column),
        session_to_html(towers_by_session, "quarter", heading="Quarters", tower_id_column=tower_id_column),
        meal_to_html(filter_pubs(pubs_for_today, "Lunch"), "Lunch") if not meals_inline else [],
        meal_to_html(filter_pubs(pubs_for_today, "Supper"), "Supper") if not meals_inline else [],
        notes_to_html(notes_for_today) if not notes_at_top else [],
    ]

def output_html(html_file,
                title,
                days,
                date_format,
                towers_by_day,
                pubs,
                day_notes,
                introduction=None,
                amenities=None,
                meals_inline=True,
                notes_at_top=False,
                day_labels={},
                style=None,
                tower_id_column='Name with dedication'):
    with open(html_file, 'w') as webstream:
        webstream.write(
            str(exprpages.page_text(
                T.body[T.h1[title],
                       [T.p(class_='introduction')[intropar] for intropar in introduction] if introduction else [],
                       [[T.div[
                           T.h2[datetime.date.fromisoformat(day_name).strftime(date_format), ": ", day_labels.get(day_name, "")],
                           day_to_html(day_name, day_labels.get(day_name, ""),
                                       towers_by_day[day_name],
                                       pubs.get(day_name, []),
                                       day_notes.get(day_name, ""),
                                       meals_inline=meals_inline,
                                       notes_at_top=notes_at_top)]
                         for day_name in days]],
                       amenities_to_html(amenities)],
                title=title,
                style_text=open(expand_filename(style)).read() if style else "")))

def output_icalendar(icalendar_filename, towers_by_day, day_names, tower_id_column='Name with dedication'):
    if icalendar_filename:
        calendar = Calendar.new()
        calendar.prodid = "ringing itinerary processor"
        for day_name in day_names:
            for session_name in ("morning", "afternoon", "evening", "peal", "quarter"):
                for event in towers_by_day[day_name][session_name]:
                    date = datetime.date.fromisoformat(day_name)
                    if (raw_start := event['Start time']) and (raw_end := event['End time']):
                        calendar.add_component(Event.new(
                            start=datetime.datetime.combine(date, datetime.datetime.strptime(raw_start, "%H:%M").time()),
                            end=datetime.datetime.combine(date, datetime.datetime.strptime(raw_end, "%H:%M").time()),
                            summary = f"Ring at {event[tower_id_column]}"))
        with open(icalendar_filename, 'w') as calstream:
            calstream.write(calendar.to_ical().decode())

def assemble_itineraries(title,
                         towers,
                         pubs,
                         first_day,
                         days,
                         date_format,
                         label,
                         day_notes,
                         introduction,
                         amenities,
                         latex,
                         html,
                         icalendar=None,
                         style=None,
                         tower_id_column='Name with dedication'):
    label = dict(label) if label else {}
    towers_by_day = collections.defaultdict(lambda: collections.defaultdict(list))
    for tower in csv.DictReader(open(expand_filename(towers))):
        if (day := tower["Day"]):
            towers_by_day[day][tower["Session"]].append(tower)
    pub_data = collections.defaultdict(list)
    if pubs:
        for pub in csv.DictReader(open(expand_filename(pubs))):
            if (day := pub["Day"]):
                pub_data[day].append(pub)
    day_notes_data = ({os.path.basename(filename).split(".")[0]: read_paragraphs(filename)
                       for filename in glob.glob(expand_filename(day_notes))}
                      if day_notes
                      else {})
    amenities = expand_filename(amenities)
    if os.path.exists(amenities):
        amenity_data = list(csv.DictReader(open(amenities)))
    first_day = datetime.date.fromisoformat(first_day) if first_day else None
    try:                        # days can be a number of days, or a list of days
        day_count = int(days)
        if first_day:
            day_names = [(first_day+datetime.timedelta(days=i)).isoformat()
                         for i in range(day_count)]
        else:
            raise RuntimeError("If --days is a count, --first-day must be given")
    except ValueError:
        # days was not a number, so treat it as a list
        day_names = [d.strip() for d in days.split(',')] if days else []
        day_count = len(day_names)
    introduction_text = read_paragraphs(introduction) if introduction else None
    print("introduction text is", introduction_text)
    output_LaTeX(latex, title,
                 day_names, date_format, towers_by_day, pub_data, day_notes_data,
                 introduction=introduction_text,
                 day_labels=label,
                 amenities=amenity_data, tower_id_column=tower_id_column)
    os.system(f"pdflatex {latex}")
    output_html(html, title,
                day_names, date_format, towers_by_day, pub_data, day_notes_data,
                day_labels=label,
                introduction=introduction_text,
                style=style,
                amenities=amenity_data, tower_id_column=tower_id_column)
    output_icalendar(icalendar, towers_by_day, day_names, tower_id_column=tower_id_column)

if __name__ == "__main__":
    assemble_itineraries(**get_args())
