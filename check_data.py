"""Quick diagnostic script to check data extraction quality."""
import sqlite3

conn = sqlite3.connect('backend/data/gate.db')
c = conn.cursor()

print("=" * 60)
print("QUESTION COUNT & MARKS PER YEAR")
print("=" * 60)
c.execute("SELECT year, section, COUNT(*), SUM(marks) FROM questions GROUP BY year, section ORDER BY year, section")
for r in c.fetchall():
    print(f"  {r[0]} | {r[1]:>10} | {r[2]:>3} questions | {r[3]:>5.0f} marks")

print("\n" + "=" * 60)
print("TOPIC WEIGHTS (CSE only, sorted by marks)")
print("=" * 60)
for year in [2019, 2020, 2021, 2023, 2025, 2026]:
    c.execute("SELECT topic_code, topic_name, total_marks, question_count FROM topic_weights WHERE year=? AND topic_code != 'APT' ORDER BY total_marks DESC", (year,))
    rows = c.fetchall()
    total = sum(r[2] for r in rows)
    print(f"\n  --- {year} (CSE total: {total:.0f} marks) ---")
    for r in rows:
        bar = "#" * int(r[2])
        print(f"  {r[0]:>5} {r[1]:<35} {r[2]:>5.0f}m  {r[3]:>2}q  {bar}")

print("\n" + "=" * 60)
print("MISSING QUESTION NUMBERS PER YEAR")
print("=" * 60)
expected = set(range(1, 66))
for year in [2019, 2020, 2021, 2023, 2025, 2026]:
    c.execute("SELECT question_no FROM questions WHERE year=?", (year,))
    found = set(r[0] for r in c.fetchall())
    missing = sorted(expected - found)
    duplicates = c.execute("SELECT question_no, COUNT(*) FROM questions WHERE year=? GROUP BY question_no HAVING COUNT(*) > 1", (year,)).fetchall()
    print(f"  {year}: found {len(found)}/65 | missing: {missing[:15]}{'...' if len(missing) > 15 else ''} | duplicates: {duplicates}")

print("\n" + "=" * 60)
print("QUESTION NUMBER RANGE PER YEAR")
print("=" * 60)
for year in [2019, 2020, 2021, 2023, 2025, 2026]:
    c.execute("SELECT MIN(question_no), MAX(question_no) FROM questions WHERE year=?", (year,))
    r = c.fetchone()
    print(f"  {year}: Q{r[0]} to Q{r[1]}")

print("\n" + "=" * 60)
print("ALGO (the anomalous subject) QUESTIONS IN 2020")
print("=" * 60)
c.execute("SELECT question_no, marks, confidence, substr(raw_text, 1, 80) FROM questions WHERE year=2020 AND topic_code='ALGO' ORDER BY question_no")
for r in c.fetchall():
    print(f"  Q{r[0]:>2} | {r[1]}m | conf={r[2]:.2f} | {r[3]}...")

conn.close()
