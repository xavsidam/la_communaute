#!/usr/bin/env python3
"""Analyse d'un export de discussion WhatsApp : occurrences d'un emoji, par membre et par jour.

Usage :
    python main.py [fichier_export] [--emoji EMOJI] [--membres "Nom1,Nom2"]
                   [--alias "Vous=Mon Nom"]
"""

Reconnaît les deux formats d'export WhatsApp :
- ancien :  "12/12/2024, 21:03 - Auteur: message"        (JJ/MM/AAAA)
- récent :  "[12/12/25, 7:11:55 AM] Auteur: message"      (MM/JJ/AA, heure 12h)

import argparse
import re
from collections import Counter, defaultdict
from datetime import datetime

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# Ancien format d'export : "12/12/2024, 21:03 - Auteur: message" (JJ/MM/AAAA)
LINE_RE_OLD = re.compile(
    r'^(?P<date>\d{1,2}/\d{1,2}/\d{4}),\s*(?P<time>\d{1,2}:\d{2})\s*-\s*'
    r'(?P<author>[^:]+):\s*(?P<msg>.*)def count_emoji(messages, emoji, member=None, start=None, end=None):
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


def ask_study_period(messages):
    """Demande la période d'étude à l'utilisateur, bornée par les dates extrêmes du fichier.

    L'utilisateur peut appuyer sur Entrée pour valider une borne (par défaut : min/max du fichier).
    """
    dates = [d for d, _, _ in messages]
    first, last = min(dates), max(dates)
    fmt = DATE_FORMAT

    print(f"Dates disponibles dans le fichier : "
          f"{first.strftime(fmt)} -> {last.strftime(fmt)}")

    def read_date(prompt, default):
        while True:
            raw = input(f"{prompt} [{default.strftime(fmt)}] : ").strip()
            if not raw:
                return default
            try:
                d = datetime.strptime(raw, fmt).date()
            except ValueError:
                print(f"  Date invalide, format attendu : {fmt}")
                continue
            if d < first or d > last:
                print(f"  Hors bornes ({first.strftime(fmt)} -> {last.strftime(fmt)})")
                continue
            return d

    print("Période d'étude (Entrée = valeur par défaut) :")
    start = read_date("  Date de début", first)
    while True:
        end = read_date("  Date de fin  ", last)
        if end >= start:
            break
        print("  La fin doit être postérieure au début, recommencez.")

    return start, end


def ask_members(messages, preselected=()):
    """Affiche la liste des membres avec des cases à cocher (texte) et retourne la sélection.

    L'utilisateur tape les numéros à (dé)cocher, séparés par des espaces,
    puis 'q' ou Entrée pour valider.
    """
    authors = sorted({author for _, author, _ in messages})
    if not authors:
        print("Aucun membre trouvé dans le fichier.")
        return []
    selected = set(a for a in preselected if a in authors)

    def render():
        print()
        for i, name in enumerate(authors, start=1):
            box = "[x]" if name in selected else "[ ]"
            print(f"  {i:>2}. {box} {name}")

    print("Sélection des membres à analyser :")
    while True:
        render()
        print("Numéros à (dé)cocher, 'a' = tout, 'n' = rien, Entrée pour valider :")
        raw = input("> ").strip().lower()
        if raw == "":
            break
        if raw == "a":
            selected = set(authors)
        elif raw == "n":
            selected = set()
        else:
            for tok in raw.replace(",", " ").split():
                if not tok.isdigit():
                    print(f"  Entrée ignorée : {tok}")
                    continue
                i = int(tok)
                if not 1 <= i <= len(authors):
                    print(f"  Numéro hors liste : {i}")
                    continue
                name = authors[i - 1]
                if name in selected:
                    selected.remove(name)
                else:
                    selected.add(name)

    return [a for a in authors if a in selected]


def main():
    parser = argparse.ArgumentParser(description="Analyse d'emoji dans un export WhatsApp.")
    parser.add_argument('file', nargs='?', default='Discussion WhatsApp avec La communauté.txt',
                        help="Chemin du fichier d'export WhatsApp.")
    parser.add_argument('--emoji', default='💩', help="Emoji à compter.")
    parser.add_argument('--membres', default='Xavier Sidambarompoulé,Kévin Champeroux,Jonathan',
                        help="Membres à analyser, séparés par des virgules.")
    parser.add_argument('--alias', action='append', default=[],
                        help="Renommer un auteur, ex: --alias \"Vous=Mon Nom\" (répéable).")
    parser.add_argument('--debut', default=None, help="Date de début (JJ/MM/AAAA).")
    parser.add_argument('--fin', default=None, help="Date de fin (JJ/MM/AAAA).")
    args = parser.parse_args()

    start = datetime.strptime(args.debut, DATE_FORMAT).date() if args.debut else None
    end = datetime.strptime(args.fin, DATE_FORMAT).date() if args.fin else None

    messages = parse_messages(args.file)
    if not messages:
        print("Aucun message parse : vérifiez le format du fichier.")
        return

    aliases = {}
    for spec in args.alias:
        if '=' in spec:
            old, new = spec.split('=', 1)
            aliases[old.strip()] = new.strip()
    messages = apply_aliases(messages, aliases)

    # Période et membres choisis interactivement par l'utilisateur
    start, end = ask_study_period(messages)
    members = ask_members(messages, preselected=[m.strip() for m in args.membres.split(',') if m.strip()])
    if not members:
        print("Aucun membre sélectionné, rien à analyser.")
        return

    period_msgs = [(d, a, m) for d, a, m in messages if start <= d <= end]
    days = (end - start).days + 1
    total = count_emoji(period_msgs, args.emoji)
    print(f"Période d'étude : {start.strftime(DATE_FORMAT)} -> {end.strftime(DATE_FORMAT)} ({days} jours)")
    print(f"Total occurrences de {args.emoji} : {total}")
    for member in members:
        occurrences = count_emoji(period_msgs, args.emoji, member=member)
        print(f"  {member} : {occurrences}, soit {occurrences / days:.2f} par jour")
        plot_member(count_by_day(period_msgs, args.emoji, member), member, args.emoji)


if __name__ == '__main__':
    main()

)
# Nouveau format d'export : "[12/12/25, 7:11:55 AM] Auteur: message" (MM/JJ/AA, 12h)
LINE_RE_NEW = re.compile(
    r'^\[(?P<date>\d{1,2}/\d{1,2}/\d{2,4}),\s*(?P<time>\d{1,2}:\d{2}(?::\d{2})?)\s*(?P<ampm>[AP]M)\]\s*'
    r'(?P<author>[^:]+?):\s*(?P<msg>.*)def count_emoji(messages, emoji, member=None, start=None, end=None):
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


def ask_study_period(messages):
    """Demande la période d'étude à l'utilisateur, bornée par les dates extrêmes du fichier.

    L'utilisateur peut appuyer sur Entrée pour valider une borne (par défaut : min/max du fichier).
    """
    dates = [d for d, _, _ in messages]
    first, last = min(dates), max(dates)
    fmt = DATE_FORMAT

    print(f"Dates disponibles dans le fichier : "
          f"{first.strftime(fmt)} -> {last.strftime(fmt)}")

    def read_date(prompt, default):
        while True:
            raw = input(f"{prompt} [{default.strftime(fmt)}] : ").strip()
            if not raw:
                return default
            try:
                d = datetime.strptime(raw, fmt).date()
            except ValueError:
                print(f"  Date invalide, format attendu : {fmt}")
                continue
            if d < first or d > last:
                print(f"  Hors bornes ({first.strftime(fmt)} -> {last.strftime(fmt)})")
                continue
            return d

    print("Période d'étude (Entrée = valeur par défaut) :")
    start = read_date("  Date de début", first)
    while True:
        end = read_date("  Date de fin  ", last)
        if end >= start:
            break
        print("  La fin doit être postérieure au début, recommencez.")

    return start, end


def ask_members(messages, preselected=()):
    """Affiche la liste des membres avec des cases à cocher (texte) et retourne la sélection.

    L'utilisateur tape les numéros à (dé)cocher, séparés par des espaces,
    puis 'q' ou Entrée pour valider.
    """
    authors = sorted({author for _, author, _ in messages})
    if not authors:
        print("Aucun membre trouvé dans le fichier.")
        return []
    selected = set(a for a in preselected if a in authors)

    def render():
        print()
        for i, name in enumerate(authors, start=1):
            box = "[x]" if name in selected else "[ ]"
            print(f"  {i:>2}. {box} {name}")

    print("Sélection des membres à analyser :")
    while True:
        render()
        print("Numéros à (dé)cocher, 'a' = tout, 'n' = rien, Entrée pour valider :")
        raw = input("> ").strip().lower()
        if raw == "":
            break
        if raw == "a":
            selected = set(authors)
        elif raw == "n":
            selected = set()
        else:
            for tok in raw.replace(",", " ").split():
                if not tok.isdigit():
                    print(f"  Entrée ignorée : {tok}")
                    continue
                i = int(tok)
                if not 1 <= i <= len(authors):
                    print(f"  Numéro hors liste : {i}")
                    continue
                name = authors[i - 1]
                if name in selected:
                    selected.remove(name)
                else:
                    selected.add(name)

    return [a for a in authors if a in selected]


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

    # Période et membres choisis interactivement par l'utilisateur
    start, end = ask_study_period(messages)
    members = ask_members(messages, preselected=[m.strip() for m in args.membres.split(',') if m.strip()])
    if not members:
        print("Aucun membre sélectionné, rien à analyser.")
        return

    period_msgs = [(d, a, m) for d, a, m in messages if start <= d <= end]
    days = (end - start).days + 1
    total = count_emoji(period_msgs, args.emoji)
    print(f"Période d'étude : {start.strftime(DATE_FORMAT)} -> {end.strftime(DATE_FORMAT)} ({days} jours)")
    print(f"Total occurrences de {args.emoji} : {total}")
    for member in members:
        occurrences = count_emoji(period_msgs, args.emoji, member=member)
        print(f"  {member} : {occurrences}, soit {occurrences / days:.2f} par jour")
        plot_member(count_by_day(period_msgs, args.emoji, member), member, args.emoji)


if __name__ == '__main__':
    main()

)
DATE_FORMAT = '%d/%m/%Y'

# Alias par défaut : numéros de téléphone de la discussion -> prénoms
DEFAULT_ALIASES = {
    '+33 6 75 55 83 57': 'Florian',
    '+33 7 72 30 68 52': 'Jonathan',
    '+33 6 69 78 49 12': 'Pierre',
    '+33 6 67 82 78 25': 'Simon',
}


def parse_messages(file_path):
    """Lit l'export une seule fois et retourne une liste de (date, auteur, message).

    Gère les deux formats d'export. Les lignes sans en-tête (retours à la ligne
    dans un message) sont rattachées au message précédent.
    """
    messages = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            m = LINE_RE_NEW.match(line)
            if m:
                date_fmt = '%m/%d/%y'
            else:
                m = LINE_RE_OLD.match(line)
                if not m:
                    if messages and line:  # suite multi-ligne du message précédent
                        messages[-1] = (messages[-1][0], messages[-1][1],
                                        messages[-1][2] + ' ' + line)
                    continue
                date_fmt = DATE_FORMAT
            try:
                d = datetime.strptime(m.group('date'), date_fmt).date()
            except ValueError:
                continue
            messages.append((d, m.group('author'), m.group('msg')))
    return messages


def apply_aliases(messages, aliases):
    """Renomme les auteurs selon un dict {ancien_nom: nouveau_nom}.

    Les alias passés en argument (--alias) sont prioritaires sur DEFAULT_ALIASES.
    """
    merged = dict(DEFAULT_ALIASES)
    merged.update(aliases or {})
    return [(d, merged.get(a, a), msg) for d, a, msg in messages]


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


def ask_study_period(messages):
    """Demande la période d'étude à l'utilisateur, bornée par les dates extrêmes du fichier.

    L'utilisateur peut appuyer sur Entrée pour valider une borne (par défaut : min/max du fichier).
    """
    dates = [d for d, _, _ in messages]
    first, last = min(dates), max(dates)
    fmt = DATE_FORMAT

    print(f"Dates disponibles dans le fichier : "
          f"{first.strftime(fmt)} -> {last.strftime(fmt)}")

    def read_date(prompt, default):
        while True:
            raw = input(f"{prompt} [{default.strftime(fmt)}] : ").strip()
            if not raw:
                return default
            try:
                d = datetime.strptime(raw, fmt).date()
            except ValueError:
                print(f"  Date invalide, format attendu : {fmt}")
                continue
            if d < first or d > last:
                print(f"  Hors bornes ({first.strftime(fmt)} -> {last.strftime(fmt)})")
                continue
            return d

    print("Période d'étude (Entrée = valeur par défaut) :")
    start = read_date("  Date de début", first)
    while True:
        end = read_date("  Date de fin  ", last)
        if end >= start:
            break
        print("  La fin doit être postérieure au début, recommencez.")

    return start, end


def ask_members(messages, preselected=()):
    """Affiche la liste des membres avec des cases à cocher (texte) et retourne la sélection.

    L'utilisateur tape les numéros à (dé)cocher, séparés par des espaces,
    puis 'q' ou Entrée pour valider.
    """
    authors = sorted({author for _, author, _ in messages})
    if not authors:
        print("Aucun membre trouvé dans le fichier.")
        return []
    selected = set(a for a in preselected if a in authors)

    def render():
        print()
        for i, name in enumerate(authors, start=1):
            box = "[x]" if name in selected else "[ ]"
            print(f"  {i:>2}. {box} {name}")

    print("Sélection des membres à analyser :")
    while True:
        render()
        print("Numéros à (dé)cocher, 'a' = tout, 'n' = rien, Entrée pour valider :")
        raw = input("> ").strip().lower()
        if raw == "":
            break
        if raw == "a":
            selected = set(authors)
        elif raw == "n":
            selected = set()
        else:
            for tok in raw.replace(",", " ").split():
                if not tok.isdigit():
                    print(f"  Entrée ignorée : {tok}")
                    continue
                i = int(tok)
                if not 1 <= i <= len(authors):
                    print(f"  Numéro hors liste : {i}")
                    continue
                name = authors[i - 1]
                if name in selected:
                    selected.remove(name)
                else:
                    selected.add(name)

    return [a for a in authors if a in selected]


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

    # Période et membres choisis interactivement par l'utilisateur
    start, end = ask_study_period(messages)
    members = ask_members(messages, preselected=[m.strip() for m in args.membres.split(',') if m.strip()])
    if not members:
        print("Aucun membre sélectionné, rien à analyser.")
        return

    period_msgs = [(d, a, m) for d, a, m in messages if start <= d <= end]
    days = (end - start).days + 1
    total = count_emoji(period_msgs, args.emoji)
    print(f"Période d'étude : {start.strftime(DATE_FORMAT)} -> {end.strftime(DATE_FORMAT)} ({days} jours)")
    print(f"Total occurrences de {args.emoji} : {total}")
    for member in members:
        occurrences = count_emoji(period_msgs, args.emoji, member=member)
        print(f"  {member} : {occurrences}, soit {occurrences / days:.2f} par jour")
        plot_member(count_by_day(period_msgs, args.emoji, member), member, args.emoji)


if __name__ == '__main__':
    main()
