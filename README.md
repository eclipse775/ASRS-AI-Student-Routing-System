# Course documentation (sections 1-8)

`Project X documentation - practice group Y.pdf` is generated from the repository, so it stays in step with the code.

1. Edit `config.json`: project number, practice group number, team members and roles, the public links (working system,
   mock-ups, YouTube video). The PDF file name is built from the two numbers.
2. Install the tools once: `pip install reportlab pillow` and Graphviz (`dot` must be on the PATH).
3. Run, from the repository root:

   ```
   python scripts/build_diagrams.py       # architecture and E/R figures
   python scripts/build_wireframes.py     # UI wireframes
   python scripts/build_documentation.py  # the PDF
   ```

4. Real usability results: copy `docs/usability/results_template.csv` to `docs/usability/results.csv`, replace the sample rows
   with your own, and build again (see `docs/usability/README.md`).

The PDF uses Times New Roman when it is installed (Windows and macOS) and the metric-compatible Liberation Serif otherwise;
build it on Windows or macOS for the exact required font. Text is 12 pt with single line spacing; tables, captions and code
use a smaller size so that they fit the page.
