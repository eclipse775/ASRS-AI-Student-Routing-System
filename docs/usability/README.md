# Usability testing kit

The scenario cards (goal, inputs, assumptions, steps, success criteria) for all 16 user stories are in section 7 of the
project documentation. To record real sessions:

1. Recruit participants that match the user profiles in the documentation (students of different years and languages,
   support officers, administrators).
2. Give each participant only the scenario card for their role. Do not hint. Note the time, the errors and any problem.
3. Copy `results_template.csv` to `results.csv`, delete the three example rows, and add one row per participant and task.
   `task_completed` is 1 or 0, `time_seconds` is the time to finish, `errors` is the number of wrong clicks or restarts.
4. Run `python scripts/build_documentation.py`. The success rate, the average time and the satisfaction per story and
   the list of problems are then added to section 7 automatically.

The example rows in `results_template.csv` are placeholders. Never leave them in `results.csv`.
