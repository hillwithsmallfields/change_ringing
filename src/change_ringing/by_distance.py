#!/usr/bin/env python3

import argparse
import csv
import os.path

def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dove", "-d",
                        default=os.path.expandvars("$SYNCED/ringing/towers.csv"))
    parser.add_argument("--visits",
                        default=os.path.expandvars("$SYNCED/ringing/by-distance-from-home.csv"))
    parser.add_argument("--count", "-n",
                        type=int, default=36)
    return vars(parser.parse_args())

def safe_int(string):
    try:
        return int(string)
    except ValueError:
        return 0

def nearest_towers_not_rung_at(visits, dove, count=36):
    with open(dove) as tower_stream:
        towers_rung_at = {safe_int(row['Tower_ID']): row
                          for row in csv.DictReader(tower_stream)}
        print(len(towers_rung_at), "towers rung at")
    with open(visits) as dist_stream:
        for row in csv.DictReader(dist_stream):
            if int(row['TowerID']) not in towers_rung_at:
                wt = int(row['Wt'])
                print("%20s % 2d %d-%d-%d" % (row['Place'], int(row['Bells']), wt//112, (wt//28)%4, wt%28))
                count -= 1
                if count == 0:
                    break

if __name__ == "__main__":
    nearest_towers_not_rung_at(**get_args())
