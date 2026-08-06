#!/usr/bin/env python3
"""
Compõe a timesheet mensal final a partir do task-sheet.csv (gerado pelo
geekbot-report.py) + fds.csv (exceções: fins de semana trabalhados e dias
com horas != 8).

Uso:
    python compose-timesheet.py --month 5 --year 2026
    # gera "May Timesheet.csv" (Date;Working hours;Task) e imprime o total

fds.csv (opcional, mesma pasta):
    date,hours,task
    2026-06-06,5,deploy de sábado
    2026-06-10,10,
    2026-06-12,0,folga

    - Datas ISO (YYYY-MM-DD). Linhas de outros meses são ignoradas.
    - Dia útil já presente no task-sheet: hours sobrescreve as 8h padrão;
      task (se preenchida) substitui a descrição do geekbot.
    - Data nova (ex: fim de semana): vira uma linha nova com a task informada.
"""
import argparse
import csv
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--month", "-m", type=int, required=True)
    p.add_argument("--year", "-y", type=int, required=True)
    p.add_argument("--input", default=os.path.join(HERE, "task-sheet.csv"))
    p.add_argument("--fds", default=os.path.join(HERE, "fds.csv"))
    p.add_argument("--output", "-o", default=None)
    return p.parse_args()


def main():
    args = parse_args()
    month_name = datetime(args.year, args.month, 1).strftime("%B")
    output = args.output or os.path.join(HERE, f"{month_name} Timesheet.csv")

    rows = {}  # iso_date -> {"hours": float, "task": str}
    with open(args.input, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = datetime.strptime(r["Date"], "%a, %m-%d-%Y")
            if d.year == args.year and d.month == args.month:
                rows[d.strftime("%Y-%m-%d")] = {"hours": 8, "task": r["Task"]}

    if os.path.exists(args.fds):
        with open(args.fds, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if not r.get("date", "").strip() or r["date"].strip().startswith("#"):
                    continue
                d = datetime.strptime(r["date"].strip(), "%Y-%m-%d")
                if d.year != args.year or d.month != args.month:
                    continue
                iso = d.strftime("%Y-%m-%d")
                hours = float(r["hours"])
                task = (r.get("task") or "").strip()
                if iso in rows:
                    rows[iso]["hours"] = hours
                    if task:
                        rows[iso]["task"] = task
                else:
                    rows[iso] = {"hours": hours, "task": task or "(preencher)"}

    rows = {k: v for k, v in rows.items() if v["hours"] != 0}

    with open(output, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Date", "Working hours", "Task"])
        for iso in sorted(rows, reverse=True):
            d = datetime.strptime(iso, "%Y-%m-%d")
            hours = rows[iso]["hours"]
            hours = int(hours) if hours == int(hours) else hours
            w.writerow([d.strftime("%a, %m-%d-%Y"), hours, rows[iso]["task"]])

    total = sum(v["hours"] for v in rows.values())
    total = int(total) if total == int(total) else total
    missing = [k for k, v in rows.items() if "MISSING GEEKBOT ENTRY" in v["task"]
               or v["task"] == "(preencher)"]
    print(f"Arquivo: {output}")
    print(f"Dias: {len(rows)} | TOTAL HORAS: {total}")
    if missing:
        print("ATENÇÃO - dias pra preencher/conferir:")
        for m in sorted(missing):
            print(f"  - {m}: {rows[m]['task']}")
    if total == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
