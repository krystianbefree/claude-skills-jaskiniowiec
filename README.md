# Jaskiniowiec

Siedzisz nad zadaniem, a Claude Code nagle wyświetla: „You've hit your session limit”. I tyle, koniec pracy na dziś.

Te dwa skille robią dwie rzeczy. Pierwszy każe Claude'owi gadać jak jaskiniowiec, czyli krótko i bez lania wody. Drugi pokazuje Ci czarno na białym, na co naprawdę idą Twoje tokeny.

## Co to w ogóle jest

Skill to zestaw instrukcji dla Claude'a do jednego konkretnego zadania. Wgrywasz go raz, a potem odpalasz jedną komendą.

GitHub to taki dysk Google, tylko na kod. Właśnie na nim jesteś.

## Dlaczego limit kończy się tak szybko

Claude przy każdej Twojej wiadomości czyta całą rozmowę od nowa. Od pierwszego zdania. To tak, jakbyś przy prostym pytaniu do księgowej czytał jej najpierw wszystkie maile z ostatniego miesiąca.

Więc im dłuższa rozmowa, tym drożej kosztuje każde kolejne „popraw to”. A wszystko, co Claude napisze, zostaje w tej rozmowie i jest czytane w kółko.

## Co jest w środku

**`/jaskiniowiec`** sprawia, że Claude odpowiada maksymalnie krótko. Bez wstępów, bez „świetne pytanie”, bez streszczania tego, co właśnie zrobił. Krótsze odpowiedzi to krótsza rozmowa, którą Claude czyta przy każdej wiadomości.

Kod, komendy i komunikaty błędów zostają dokładne. A tam, gdzie skrót mógłby narobić szkody, Claude dalej pisze normalnie: przy ostrzeżeniach, przed usuwaniem czegoś, w pytaniach do Ciebie i w tekstach dla innych ludzi.

**`/tokeny`** przegląda Twoje sesje z Claude Code i pokazuje, gdzie realnie znika limit:

- które sesje urosły najbardziej i ile kosztowały,
- ile razy wróciłeś do długiej rozmowy po przerwie i Claude musiał wczytać ją od zera,
- które skille masz zainstalowane, ale ich nie używasz, choć ich opisy doklejają się do każdej Twojej wiadomości,
- które zadania się powtarzają, także te odpalane automatycznie.

Raport czyta tylko pliki z Twojego komputera. Nic nigdzie nie wysyła i niczego sam nie zmienia. Jeśli zechcesz coś posprzątać, Claude najpierw zapyta.

Ile dokładnie zaoszczędzisz? Nie wiem i nikt Ci tego uczciwie nie powie, bo to zależy od tego, jak pracujesz. Za to `/tokeny` pokaże Ci, gdzie u Ciebie przecieka.

## Instalacja

Bez terminala. Masz dwie drogi.

**Sposób 1: niech Claude zrobi to za Ciebie**

Otwórz Claude Code i wklej:

> Zainstaluj mi skille z tego repo na GitHubie: https://github.com/krystianbefree/claude-skills-jaskiniowiec
>
> Są w nim dwa foldery, jaskiniowiec i tokeny. Skopiuj każdy w całości do ~/.claude/skills/. Przeprowadź mnie przez to, czego będziesz ode mnie potrzebować.

Claude pobierze pliki i wrzuci je w odpowiednie miejsce. Jeśli nie da rady zrobić tego sam, powie Ci, co kliknąć.

**Sposób 2: pobierz pliki**

1. Kliknij zielony przycisk **Code** na górze tego repo i wybierz **Download ZIP**.
2. Rozpakuj go.
3. Otwórz Claude Code i wklej:

> Mam pobrane repo ze skillami jaskiniowiec i tokeny. Zainstaluj je i przeprowadź mnie przez to krok po kroku.

## Jak tego używać

**Jaskiniowiec**

- `/jaskiniowiec` włącza tryb do końca sesji.
- `normalnie` wyłącza.

Chcesz, żeby działał zawsze, bez wpisywania komendy? Dopisz do swojego pliku `CLAUDE.md` jedną linijkę:

> Zawsze odpowiadaj w trybie jaskiniowca (skill jaskiniowiec).

**Tokeny**

- `/tokeny` pokazuje ostatnie 30 dni.
- `/tokeny 7` pokazuje ostatni tydzień.

Albo po prostu zapytaj: „na co idą moje tokeny?”.

## Gdzie to działa

- **Jaskiniowiec:** Claude Code i Claude Cowork.
- **Tokeny:** tylko Claude Code, bo czyta logi z Twojego komputera. Potrzebuje Pythona 3. Na Macu zwykle już go masz, a jak nie, Claude Ci go doinstaluje.

## Skąd to jest

Pomysł na jaskiniowca podpatrzyłem w projekcie [caveman](https://github.com/JuliusBrussee/caveman) Juliusa Brussee. Tamto narzędzie jest dużo większe, a ja chciałem czegoś prostego, po polsku, do wgrania w minutę. Więc napisałem to od nowa.
