---
name: tokeny
description: "Pokazuje, na co realnie idą tokeny i limit w Claude Code: długie sesje, powroty do rozmowy po przerwie, nieużywane skille doklejane do każdej wiadomości i zadania, które się powtarzają. Czyta tylko lokalne logi, niczego nie wysyła. Wyzwalacze: '/tokeny', 'na co idą moje tokeny', 'czemu tak szybko kończy mi się limit', 'co zjada mi limit', 'where do my tokens go'."
---

# Tokeny

Raport z lokalnych logów Claude Code: gdzie znika limit i co z tym zrobić.

## Kroki

1. Skrypt `tokeny.py` leży w tym samym folderze co ten plik. Odpal go:

   ```bash
   python3 "<folder tego skilla>/tokeny.py" --dni 30
   ```

   Jeśli użytkownik podał liczbę dni (np. `/tokeny 7`), przekaż ją w `--dni`. Na Windowsie, gdy `python3` nie istnieje, użyj `python`.

2. Pokaż raport w całości, bez przeliczania liczb.

3. Pod raportem dopisz maksymalnie trzy rzeczy do zrobienia, od tej, która zjada najwięcej. Prosto, bez żargonu. Każda w jednym zdaniu: co zrobić i ile to dotyczy kosztu (procent z raportu).

4. Niczego nie usuwaj ani nie zmieniaj sam. Jeśli użytkownik chce posprzątać nieużywane skille:
   - pokaż listę i zapytaj o każdy skill albo całą grupę (np. wszystkie `firecrawl-*`),
   - zamiast kasować, przenieś folder do `~/.claude/skills-wylaczone/`, żeby dało się go łatwo przywrócić,
   - skille z wtyczek wyłącza się przez `/plugin`, nie przez usuwanie plików.

## Zasady

- Liczby to szacunki z logów, nie rachunek. Tak je opisuj.
- Działa tylko w Claude Code, bo czyta pliki z komputera (`~/.claude/projects`). W Claude Cowork albo w czacie na claude.ai powiedz wprost, że tu raport nie zadziała.
- Brak użycia skilla w logach nie znaczy, że nigdy nie będzie potrzebny. Zostaw tę decyzję użytkownikowi.
