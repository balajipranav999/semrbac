# RBAC Role Permission Generator: step-by-step guide to the web UI

This guide walks a new user through every screen of the web UI, from starting the app to reading the validation results.

The UI does two things, one after the other:

1. **Generation pipeline** (PA, role-permission assignment). You give it a list of roles with a short description each. A language model writes the permissions each role needs. The roles are yours; only their permissions are generated.
2. **Validation pipeline.** You give it the real permissions of the same roles. It scores the closeness in meaning of the generated permissions.

An **optional add-on** at the end of the page, off by default, gives synthetic users the roles (UA, user-role assignment), for example as input for role mining (Steps 12-13).

> The bundled sample data (Azure roles) lets you try every step without preparing files. Your results depend on the model and the settings you choose.

**Video walkthrough** (5 min, no sound): [videos/generator_walkthrough.mp4](videos/generator_walkthrough.mp4). It goes through every sidebar setting, the example files, the sample data, typed and ground-truth permission counts, the prompt preview, a generation of all 115 roles with Ollama (llama3.1:8b; the wait of about two hours on a laptop CPU is sped up), the generated permissions, the validation results and the optional synthetic users.

**Contents**

- [Step 0. Start the app](#step-0-start-the-app)
- [Step 1. The page at a glance](#step-1-the-page-at-a-glance)
- [Step 2. Choose the language model](#step-2-choose-the-language-model)
- [Step 3. Choose the prompting strategy and the number of permissions](#step-3-choose-the-prompting-strategy-and-the-number-of-permissions)
- [Step 4. Upload your files](#step-4-upload-your-files)
- [Step 5. Or try the sample data](#step-5-or-try-the-sample-data)
- [Step 6. Check the prompt before you run](#step-6-check-the-prompt-before-you-run)
- [Step 7. Optional: a number of permissions for each role](#step-7-optional-a-number-of-permissions-for-each-role)
- [Step 8. Run the generation](#step-8-run-the-generation)
- [Step 9. Review the generated permissions](#step-9-review-the-generated-permissions)
- [Step 10. Validate against real roles](#step-10-validate-against-real-roles)
- [Step 11. Read the validation results](#step-11-read-the-validation-results)
- [Step 12. Optional: give the roles to synthetic users](#step-12-optional-give-the-roles-to-synthetic-users)
- [Step 13. Optional: read the user assignments](#step-13-optional-read-the-user-assignments)
- [Step 14. Explore the knowledge base](#step-14-explore-the-knowledge-base)
- [Step 15. Method overview and disclaimer](#step-15-method-overview-and-disclaimer)
- [Troubleshooting](#troubleshooting)
- [Checklist](#checklist)

---

## Step 0. Start the app

1. Install the project once, from the repository root:

   ```bash
   pip install -e ".[generator]"
   ```

2. Pick a language model:
   - **Ollama (default, runs on your machine, nothing leaves it).** Install Ollama from <https://ollama.com>, then run `ollama pull llama3.1:8b` once and keep `ollama serve` running.
   - **OpenAI or Gemini.** You need an API key. You can type it into the app later (Step 2), or set `OPENAI_API_KEY` / `GEMINI_API_KEY` before you start.

3. Start the UI:

   ```bash
   streamlit run semrbac/generator/app.py
   ```

4. Your browser opens <http://localhost:8501>. If it does not, open that address yourself.

---

## Step 1. The page at a glance

![The start page of the RBAC Role Permission Generator](images/ui_page.png)

| # | Part | Purpose |
|---|---|---|
| 1 | **Settings** (sidebar on the left) | Language model, prompting strategy, number of permissions, advanced options. |
| 2 | **Use the sample data** switch | Off: you upload your own files. On: the bundled Azure files are used, so you can try the app without preparing anything. |
| 3 | **Short disclaimer** | The generated permissions are suggestions. The full disclaimer is at the bottom of the page. |
| 4 | **Generation pipeline** | Upload role descriptions and write their permissions with the language model. |
| 5 | **Validation pipeline** | Compare the generated permissions with the real permissions of the roles. |
| 6 | **Result tabs** | *Generated permissions*, *Validation results* and *Knowledge base*. They fill in after you run the steps. |
| 7 | **Optional: assign the roles to synthetic users** switch | Off by default. Shows the synthetic-users step and its results (Steps 12-13). |

Work from top to bottom: **settings → generation pipeline → validation pipeline → results**.

---

## Step 2. Choose the language model

1. **Provider.** *Ollama* (default) runs the model on your own machine. *OpenAI* and *Gemini* are cloud services and need an API key.
2. **Model name.** The default is filled in for each provider (for Ollama `llama3.1:8b`). For Ollama, the model must already be pulled (`ollama pull <name>`).
3. **Platform (optional).** For example `AWS IAM` or `Google Cloud IAM`. It is named in the prompt. Leave it empty for a platform-neutral prompt.

If Ollama is not running, a yellow box in the sidebar says so, and the **Generate permissions** button stays disabled. Start `ollama serve` and refresh the page, or switch to OpenAI or Gemini.

**Using OpenAI or Gemini:**

1. Select **OpenAI** or **Gemini**.
2. Paste **your API key**. It is kept only for your browser session and is never saved to disk. (If the key is already configured for the app, this field does not appear.)
3. The **privacy note** reminds you that role descriptions and prompts are sent to that provider. Use Ollama if your role data must stay on your machine.

---

## Step 3. Choose the prompting strategy and the number of permissions

1. **Prompting strategy.** The model input besides the role name and description:

   | Strategy | The prompt also contains | You need to upload |
   |---|---|---|
   | Zero-shot | nothing else | roles only |
   | Few-shot | a few example roles, to show the expected style | roles + example roles |
   | RAG | the documented permissions closest to the role description | roles + knowledge base source |
   | RAG + few-shot (default) | both | roles + example roles + knowledge base source |

2. **Permissions per role.** The number of permissions the model writes for each role:
   - *Model decides*: as many as the role needs, up to a maximum (default).
   - *Fixed number*: the same number for every role.
   - *Range*: between a minimum and a maximum.
   - *Per role*: every role gets its own number (see [Step 7](#step-7-optional-a-number-of-permissions-for-each-role)).
3. **Maximum** (or the fields of the mode you chose). Longer answers are cut at this number.
4. **Advanced.** Temperature, the number of reference entries and example roles in each prompt, how the example roles are chosen (at random, at random without a seed, or the most similar descriptions), the random seed, the similarity model, and the PDF reading mode. The defaults are fine for a first run.

---

## Step 4. Upload your files

With **Use the sample data** off, the generation pipeline asks for your files. Hover over the **?** of an upload field to see what the file contains and its columns. The **Example file** button under it shows a small example file from the Azure sample data, exactly as it is, and lets you download it as a template.

![The upload fields of the generation pipeline](images/ui_upload_fields.png)

| Role descriptions | Example roles (few-shot) | Knowledge base source |
|---|---|---|
| ![Example file: role descriptions](images/ui_example_roles.png) | ![Example file: few-shot example roles](images/ui_example_fewshot.png) | ![Example file: knowledge base](images/ui_example_kb.png) |

1. **Role descriptions (CSV), required.** One row per role:

   ```csv
   role,description
   Helpdesk Administrator,Can reset passwords for non-administrators and read user profiles.
   Groups Administrator,Can create and manage groups and group settings.
   ```

   Optionally add a `count` column with the number of permissions per role (used by *Per role* mode, Step 7).

2. **Example roles (CSV)**, only for *Few-shot* and *RAG + few-shot*. Roles that already have permissions, one row per permission:

   ```csv
   role,permission,description
   User Administrator,microsoft.directory/users/create,Create users
   User Administrator,microsoft.directory/users/password/update,Reset passwords of users
   ```

   A few of them are shown in each prompt to set the style. A role is never shown as its own example.

3. **Knowledge base source (PDF or CSV)**, for *RAG* and *RAG + few-shot*. Your platform's permission documentation: a PDF (for example a permissions reference) or a CSV catalogue with a name and a description per permission. It is processed on the first run. **Do not upload the real role permissions here.**

4. **Missing inputs.** This line lists the files you still need to upload. Fields that the chosen strategy does not need are greyed out.

5. **Generate permissions** becomes clickable once everything needed is there.

Column names are matched without regard to upper or lower case (`role`, `role name`, `description`, `permission description`, ...).

---

## Step 5. Or try the sample data

Switch **Use the sample data** on to fill everything in with the bundled Azure files:

![The generation pipeline with the sample data](images/ui_sample_data.png)

1. **Sample data on.** The switch at the top right.
2. **Files filled in.** The fields now show the bundled files, marked *(sample)*.
3. **Your roles.** Every role of the file, with its description and the number of permissions that will be asked for.
4. **Settings summary.** Strategy, provider, model and count rule at a glance.
5. **Preview prompt.** See the exact model input (Step 6).
6. **Generate permissions.** Start (Step 8).

---

## Step 6. Check the prompt before you run

Click **Preview prompt**. Nothing is sent to the model.

![The prompt preview](images/ui_prompt_preview.png)

1. **Pick a role** to preview.
2. **The exact prompt**: the role name and description, the example roles and documented permissions (depending on the strategy), and the rules, including the number of permissions to write.

Close the window with the **×** or the Esc key.

---

## Step 7. Optional: a number of permissions for each role

Use this if you know the number of permissions each role should have.

**In the sidebar:**

1. Under *Permissions per role*, choose **Per role**.
2. **Fallback maximum.** Roles without a number are treated as *Model decides*, up to this maximum.

**In the generation pipeline:**

1. **Source of the numbers:**
   - *From my roles file*: the `count` column of your roles CSV (appears only if the file has one).
   - *From the ground-truth counts*: the number of real permissions of each role, from a counts file (`role,count`). The file holds only the numbers, no permissions.
   - *Type them in*: start with an empty column and enter a number for each role yourself. No file is needed.
2. **Permission counts (CSV)**: shown for *From the ground-truth counts*. Upload a file with a `role` and a `count` column; **Example file** shows the format. With the sample data on, `Azure_Role_Permission_Counts.csv` is used.
3. **Note.** When the counts come from the ground truth, the model knows the number of real permissions of each role, as in the original study. The results are then not fully independent of the ground truth. The saved settings file records this.
4. **Edit any number.** Double-click a cell in the *Permissions* column to change it, or clear it to let the model decide for that role.
5. **Roles with a number.** The count of roles that have a number, and the rule for the others.

The prompt of each role then says *Write exactly N permissions*. Check it with **Preview prompt**.

---

## Step 8. Run the generation

Click **Generate permissions**. A progress bar shows which role is being written (*Role 3 of 115: ...*). With a local model this takes a few seconds to a minute per role; the first run also prepares the knowledge base.

![The generation pipeline after a run](images/ui_generation_done.png)

1. **Generate permissions**: click it again at any time to start over with the current settings.
2. **Roles with permissions**: the roles that got permissions.
3. **Average per role**: the average number of permissions per role.
4. **Distinct permissions**: permissions that mean the same thing are given the same wording in every role, so this counts each permission once.

---

## Step 9. Review the generated permissions

Open the **Generated permissions** tab below the two steps.

![The Generated permissions tab](images/ui_generated_roles.png)

1. **Tab**: *Generated permissions*.
2. **Find a role**: type part of a role name.
3. **Pick a role** from the list.
4. **Model's permissions**: the permissions the language model wrote for the role, with the model and strategy used.
5. **Prompt used**: the exact prompt sent for this role.
6. **All permissions**: every permission and the roles that use it.
7. **Count per role**: number of permissions per role.
8. **Downloads**:
   - *Role map (JSON)*: `{"role": ["permission", ...]}`, the main result.
   - *All permissions (CSV)*.
   - *Settings used (JSON)*: every setting of the run, so you can repeat or report it.

**Review every role before you use it.** The permissions are suggestions from a language model.

---

## Step 10. Validate against real roles

You need the real permissions of (some of) the same roles.

![The validation pipeline after a run](images/ui_validation_pipeline.png)

| Ground truth | Role map |
|---|---|
| ![Example file: ground truth](images/ui_example_ground_truth.png) | ![Example file: role map](images/ui_example_role_map.png) |

1. **Real roles (ground truth).** A CSV with one row per real permission, the same format as the example roles:

   ```csv
   role,permission,description
   Helpdesk Administrator,microsoft.directory/users/password/update,Reset passwords of non-administrators
   ```

   Role names must match the roles file exactly. Only roles in both files are compared.
2. **Roles to validate.** *From the generation pipeline* (the roles you just generated) or *Upload a role map* (a JSON file `{"role": ["permission", ...]}` from an earlier run or any other source; see its **Example file**).
3. **PDF report**: also write a detailed PDF report (slower).
4. **Run validation.**

When it finishes, the main scores of the language model appear in the box:

- **Alignment**: the closeness in meaning of the generated permissions to the real ones, from 0 to 1. The main number.
- **Precision**: the alignment score, the mean similarity of the matched generated / real pairs.
- **Recall**: the total similarity of the matched pairs divided by the number of real permissions; missed permissions count 0.
- **F1**: the balance of precision and recall.

---

## Step 11. Read the validation results

Open the **Validation results** tab.

![One role in the Validation results tab](images/ui_validation_results.png)

1. **Tab**: *Validation results*.
2. **Summary**: all scores of the validated role map.
3. **Meaning of the numbers**: explains every column.
4. **Method**: the language model, or the name of the uploaded role map.
5. **Role**: choose a role. The list below is sorted by alignment, best first.
6. **Scores of the role**: precision, recall, F1, and generated / real counts.
7. **Matched pairs**: each generated permission next to the real permission it was paired with, and their similarity.
8. **Missed permissions**: real permissions that were not generated. To the left: generated permissions with no real partner.
9. **Downloads**: the full results (JSON) and the PDF report.

Reading tip: a high precision with a low recall usually means the model wrote fewer permissions than the real role has. Compare *Generated / real* for that role.

---

## Step 12. Optional: give the roles to synthetic users

Not needed for generating or validating roles. Switch on **Optional: assign the roles to synthetic users** near the bottom of the page. The **Synthetic users (optional)** box makes synthetic users and gives them the roles (UA), then lists the permissions each user holds (UPA = UA × PA), for example as input for role mining. The result can be compared with the Azure user-role assignment data.

1. **Roles to assign.** *From the generation pipeline* (the roles you just generated) or *Upload a role map* (JSON `{"role": ["permission", ...]}`; see its **Example file**).
2. **Users.** The number of synthetic users (`User_1`, `User_2`, ...). Default 671, as many as the Azure users who hold a role.
3. **Min / Max roles per user.** Each user gets a number of roles between the two.
4. **Method:**
   - *Role groups + random draw* (default): roles are grouped by similarity in meaning, and each user draws roles guided by the groups.
     - *Roles of one user*: *Spread over groups* (roles from different groups first, as in the original prototype) or *Mostly one group* (like one job area).
     - *Role groups*: 0 finds the number of groups automatically.
   - *Language model*: the model reads the roles and their permissions and assigns them, a batch of users per prompt (*Users per prompt*, *Permissions shown per role*).
   - *Random (baseline)*: roles drawn at random, ignoring their meaning. For comparison.
5. **Every role to at least one user.** On by default.
6. **Compare with user-role assignments.** With the sample data, the Azure user-role assignment data is used. Otherwise upload your own file of which users hold which roles (see its **Example file**). Role names must match the role map.
7. **Run user assignment.**

When it finishes, the main numbers appear in the box:

- **Users**: the number of synthetic users.
- **Roles per user**: the average number of roles of a user.
- **Users per role**: the average number of users of a role.
- **Roles without users**: roles that no user got. Add users or raise the maximum roles per user.

---

## Step 13. Optional: read the user assignments

The results appear below the box.

1. **Synthetic users**: a note that the users are made up.
2. **Summary line**: users, roles, method, roles per user and the number of role groups.
3. **Find a user or role**: type part of a user or role name.
4. **Pick a user** from the list.
5. **Roles** of the user, and the **Permissions** the user holds: the union of the permissions of these roles.
6. **Users per role** and **Roles per user**: two bar charts.
7. **Role groups**: the roles in each group, by similarity in meaning.
8. **Role similarity**: the mean similarity of the permissions of every two roles.
9. **Compared with the real user assignments** (if switched on in Step 12):
   - **Roles per user**: the mean for the synthetic and the real users.
   - **Roles-per-user distance**: Jensen-Shannon distance of the two roles-per-user histograms (0 = the same).
   - **Role popularity (Spearman)**: rank correlation of the number of users per role.
   - **Co-assigned pairs (Jaccard)**: overlap of the role pairs that some user holds together.

   Synthetic and real users are not paired, so only distributions over the roles found in both files are compared.
10. **Downloads**:
    - *User assignments (CSV)*: one row per user with its roles.
    - *UA matrix (CSV)* and *UPA matrix (CSV)*: users × roles and users × permissions, 0/1.
    - *Role permissions (CSV)* and *Role similarity (CSV)*.

    `user_assignment.csv` and `permission_assignment.csv` have the format of the Azure data, so the role miner can run on them.

The users are synthetic: they describe no real person or organisation.

---

## Step 14. Explore the knowledge base

The **Knowledge base** tab shows the permission entries taken from your documentation.

![Search by meaning in the Knowledge base tab](images/ui_knowledge_base.png)

1. **Tab**: *Knowledge base*.
2. **Search by meaning**: describe a role or a task in your own words and press Enter.
3. **Closest entries**: the entries closest in meaning, with a similarity score. RAG shows these entries to the model for a role description.
4. **Filter**: filter all entries by a word.
5. **All entries**: every entry, with its name and description.

If you uploaded a new source, the tab offers **Build the knowledge base**. It is also built automatically on the first generation run.

---

## Step 15. Method overview and disclaimer

Scroll to the bottom of the page.

1. **Generation pipeline**: the path from the role descriptions to the permissions, the strategies and the count options.
2. **Validation pipeline**: the pairing and scoring of generated and real permissions, and the meaning of each number.
3. **Optional: synthetic users**: the role groups, the assignment methods and the comparison numbers.
4. **Disclaimer**: please read it before you share or use any result. In short: this is a research prototype, the permissions are suggestions that a person who knows the platform must review, a high score is not an approval, and with OpenAI or Gemini your role descriptions are sent to that provider.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| *Ollama is not running* in the sidebar; Generate permissions is disabled | Start `ollama serve`, refresh the page. Or choose OpenAI or Gemini. |
| *Upload role descriptions, ...* under the generation pipeline | Upload the files listed; the chosen strategy needs them. Or switch the strategy (Step 3). |
| *Enter your OpenAI API key in the sidebar* | Paste the key (Step 2). |
| *The model returned nothing*, or *Error from ollama: model ... not found* in the progress box | For Ollama run `ollama pull <model name>` (check with `ollama list`); for OpenAI and Gemini check the model name, the API key and its quota. |
| *No role name appears in both files* after validation | Role names must be written the same way in the roles file and the ground truth. |
| *None of these roles appears in that file* (Per role mode) | The role names in the ground truth or roles file do not match. |
| The page shows an error after the code was updated | Stop the app (Ctrl+C in its terminal) and start it again. |
| Generation is slow | Each role takes one call to the model (about 30 s to a minute per role with llama3.1:8b on a laptop CPU, one to two hours for the 115 sample roles; a role with a long answer can take much longer). For a test, upload a roles file with fewer roles, or use a smaller or a cloud model. |

Every run is saved in `outputs/generator/app/<session>/`, one folder per browser session. Folders older than a day are removed.

---

## Checklist

1. Start the app and choose the **provider** and **model** (Step 2).
2. Choose the **strategy** and the **number of permissions** (Step 3).
3. Upload the **files** the strategy needs, or switch on the **sample data** (Steps 4–5).
4. Optionally check the **prompt** (Step 6) and set **per-role numbers** (Step 7).
5. **Generate permissions** and **review** them for every role (Steps 8–9).
6. Upload the **real roles** and **run validation** (Steps 10–11).
7. Optionally, give the roles to **synthetic users** and read the **user assignments** (Steps 12–13).
8. **Download** the role map and the settings used.
