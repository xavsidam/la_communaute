#!/usr/bin/env python3
"""Analyse d'un export de discussion WhatsApp : occurrences d'un emoji, par membre et par jour.

Usage :
    python main.py [fichier_export] [--emoji EMOJI] [--membres "Nom1,Nom2"]
"""

import argparse
import re
from collections import Counter, defaultdict
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# Format d'une ligne d'export WhatsApp : "12/12/2024, 21:03 - Auteur: message"
LINE_RE = re.compile(
    r'^(?P<date>\d{1,2}/\d{1,2}/\d{4}),\s*(?P<time>\d{1,2}:\d{2})\s*-\s*'
    r'(?P<author>[^:]+):\s*(?P<msg>.*)$'
)
DATE_FORMAT = '%d/%m/%Y'


def parse_messages(file_path):
    """Lit l'export une seule fois et retourne une liste de (date, auteur, message)."""
    messages = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            m = LINE_RE.match(line.strip())
            if not m:
                continue  # en-tête, messages multi-lignes, etc.
            try:
                d = datetime.strptime(m.group('date'), DATE_FORMAT).date()
            except ValueError:
                continue
            messages.append((d, m.group('author'), m.group('msg')))
    return messages


def count_emoji(messages, emoji, member=None, start=None, end=None):
    """Compte les occurrences de l'emoji, éventuellement filtré par membre et période."""
    emoji_re = re.compile(re.escape(emoji))
    count = 0
    for d, author, msg in messages:
        if member is not None and author != member:
            continue
        if start is not None and not (start <= d <= end):
            continue
        count += len(emoji_re.findall(msg))
    return count


def count_by_day(messages, emoji, member):
    """Retourne un dict {date: nombre d'occurrences} pour un membre donné."""
    emoji_re = re.compile(re.escape(emoji))
    counts = defaultdict(int)
    for d, author, msg in messages:
        if author == member:
            counts[d] += len(emoji_re.findall(msg))
    return dict(sorted(counts.items()))


def plot_member(counts_by_day, member, emoji):
    """Trace le nombre d'occurrences par jour + cumul, et sauvegarde en PNG."""
    if not counts_by_day:
        print(f"Aucune occurrence pour {member}, graphique ignoré.")
        return
    dates = list(counts_by_day)
    values = list(counts_by_day.values())
    cumulative = []
    total = 0
    for v in values:
        total += v
        cumulative.append(total)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(dates, values, marker='o', label=f"{emoji} par jour")
    ax.plot(dates, [total / len(values)] * len(values), linestyle='--',
            color='green', label='Moyenne par jour')
    ax.set_xlabel('Dates')
    ax.set_ylabel(f"Nombre de {emoji}")
    ax.set_title(f"Occurrences de {emoji} par jour pour {member}")
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=5, maxticks=10))
    ax.tick_params(axis='x', rotation=45)
    ax.legend(loc='upper left')

    ax2 = ax.twinx()
    ax2.plot(dates, cumulative, color='red', label='Cumul')
    ax2.set_ylabel('Nombre accumulé', color='red')
    ax2.tick_params(axis='y', labelcolor='red')
    ax2.set_ylim(bottom=0)

    fig.tight_layout()
    safe_name = re.sub(r'[^\w\-.]', '_', member)
    fig.savefig(f"{safe_name}.png", dpi=150)
    print(f"Graphique sauvegardé : {safe_name}.png")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Analyse d'emoji dans un export WhatsApp.")
    parser.add_argument('file', nargs='?', default='Discussion WhatsApp avec La communauté.txt',
                        help="Chemin du fichier d'export WhatsApp.")
    parser.add_argument('--emoji', default='💩', help="Emoji à compter.")
    parser.add_argument('--membres', default='Xavier Sidambarompoulé,Kévin Champeroux,Jonathan',
                        help="Membres à analyser, séparés par des virgules.")
    parser.add_argument('--debut', default=None, help="Date de début (JJ/MM/AAAA).")
    parser.add_argument('--fin', default=None, help="Date de fin (JJ/MM/AAAA).")
    args = parser.parse_args()

    start = datetime.strptime(args.debut, DATE_FORMAT).date() if args.debut else None
    end = datetime.strptime(args.fin, DATE_FORMAT).date() if args.fin else None

    messages = parse_messages(args.file)
    if not messages:
        print("Aucun message parse : vérifiez le format du fichier.")
        return

    first, last = messages[0][0], messages[-1][0]
    days = (last - first).days + 1
    total = count_emoji(messages, args.emoji, start=start, end=end)
    print(f"Période : {first.strftime(DATE_FORMAT)} -> {last.strftime(DATE_FORMAT)} ({days} jours)")
    print(f"Total occurrences de {args.emoji} : {total}")

    members = [m.strip() for m in args.membres.split(',') if m.strip()]
    for member in members:
        occurrences = count_emoji(messages, args.emoji, member=member, start=start, end=end)
        print(f"  {member} : {occurrences}, soit {occurrences / days:.2f} par jour")
        plot_member(count_by_day(messages, args.emoji, member), member, args.emoji)


if __name__ == '__main__':
    main()
