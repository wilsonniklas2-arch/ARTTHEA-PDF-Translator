# ARTTHEA PDF Translator

Standalone GitHub Actions project for translating the ARTHEA SCREEN technical manual from English to German with DeepL.

## Einrichtung

1. Stelle das Repository auf **Private**, falls das Handbuch nicht öffentlich sein soll.
2. Unter **Settings → Secrets and variables → Actions → New repository secret** den Secret anlegen:
   - Name: `DEEPL_API_KEY`
   - Value: dein DeepL API Authentication Key.
3. Das englische PDF in den Ordner `input/` hochladen.
4. Unter **Actions → Translate technical PDF to German → Run workflow** starten.

Der Workflow startet auch automatisch, wenn eine PDF unter `input/` neu hochgeladen oder geändert wird.

## Ergebnis

Nach erfolgreichem Lauf den Workflow-Run öffnen und das Artifact **ARTEA-Screen-German-PDF** herunterladen.

## Grenzen und Qualitätskontrolle

- Der Workflow behält die Originalseiten, Bilder und Vektorgrafiken bei und ersetzt extrahierbare Textblöcke durch DeepL-Übersetzungen in den ursprünglichen Textbereichen.
- Deutscher Text ist häufig länger. Die Schriftgröße kann verkleinert werden; nicht passende Blöcke werden im Workflow-Protokoll gemeldet und zusätzlich in `output/text_overflow_review.txt` dokumentiert.
- Text in Screenshots, Rasterbildern oder in Pfade umgewandelte Beschriftungen wird nicht übersetzt.
- Tabellen, mehrspaltige Layouts, Warnhinweise und technische Fachbegriffe müssen Seite für Seite geprüft werden.
- Das Ergebnis ist eine automatisch übersetzte Arbeitsfassung, keine zertifizierte oder sicherheitsfreigegebene technische Übersetzung.

## Lokal ausführen

```bash
python -m pip install -r requirements.txt
export DEEPL_API_KEY="dein-key"
python src/translate_pdf.py
```
