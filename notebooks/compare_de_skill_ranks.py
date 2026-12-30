# Databricks notebook source
# MAGIC %md
# MAGIC # Does a 500-character cutoff change skill rankings?
# MAGIC
# MAGIC Run this optional check from the repository root or notebooks directory
# MAGIC with requests installed. Set THEJOBSAPI_KEY in the environment using
# MAGIC a key with German access and switch RUN_SAMPLE to True locally.
# MAGIC One run requests the first page of up to 100 German postings with
# MAGIC "data analyst" in the title. It uses your account allowance.
# MAGIC
# MAGIC This is a live convenience sample. It misses other job titles and
# MAGIC German-language synonyms. The page may change between runs.
# MAGIC We keep one row per ID with a title and nonblank description.
# MAGIC Short descriptions stay in the denominator as unchanged pairs.
# MAGIC Full means all the text returned by the provider.
# MAGIC
# MAGIC Both passes use the same title and the project's matcher and dictionary.
# MAGIC Only the description length changes. This isolates truncation within
# MAGIC this page. It cannot establish the effect across Adzuna or all of DACH.
# MAGIC No pipeline tables or raw postings are written.

# COMMAND ----------

import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

root = Path.cwd()
if root.name == "notebooks":
    root = root.parent
sys.path.insert(0, str(root / "src"))
from matcher import extract

RUN_SAMPLE = False
QUERY = {"country": "DE", "title": '"data analyst"', "limit": 100}


def fetch_page():
    import requests

    key = os.getenv("THEJOBSAPI_KEY", "").strip()
    if not key:
        raise ValueError("Set THEJOBSAPI_KEY with Germany access first.")
    response = requests.get(
        "https://api.thejobsapi.com/v1/jobs",
        headers={"Authorization": f"Bearer {key}"},
        params=QUERY,
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["jobs"]


# COMMAND ----------

def compare(jobs):
    seen = set()
    short, full = Counter(), Counter()
    longer = changed = 0
    for job in jobs:
        job_id = job.get("id")
        title = job.get("title") or ""
        text = job.get("description_text") or ""
        if job.get("country") != "DE" or not job_id or job_id in seen:
            continue
        if not title.strip() or not text.strip():
            continue
        seen.add(job_id)
        prefix = title + " . "
        before = set(extract(prefix + text[:500]))
        after = set(extract(prefix + text))
        short.update(before)
        full.update(after)
        longer += len(text) > 500
        changed += before != after
    if not seen:
        raise ValueError("No usable German pairs in this page.")
    print(f"Returned {len(jobs)}, paired {len(seen)}, over 500 chars {longer}, "
          f"changed skill sets {changed}")
    return short, full


# COMMAND ----------

# MAGIC %md
# MAGIC Counts are distinct postings mentioning each skill. Ties share a rank
# MAGIC (1, 1, 3). A dash means no mentions in that pass. Read the two ranks
# MAGIC together to see whether a skill changes position even if its count rises.
# MAGIC A cutoff can also split a word and create a match lost in the full text.

# COMMAND ----------

def rank(counts, skill):
    if not counts[skill]:
        return "-"
    return 1 + sum(count > counts[skill] for count in counts.values())


def show(short, full):
    print(f"{'Skill':24} {'N 500':>7} {'N full':>7} {'Rank 500':>10} {'Rank full':>10}")
    for skill in sorted(short.keys() | full.keys(), key=lambda s: (-full[s], s)):
        print(f"{skill:24} {short[skill]:7} {full[skill]:7} "
              f"{rank(short, skill):>10} {rank(full, skill):>10}")


if RUN_SAMPLE:
    print(datetime.now(timezone.utc).isoformat(), QUERY)
    show(*compare(fetch_page()))
