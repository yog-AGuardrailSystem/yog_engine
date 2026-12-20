# YOG — Final Presentation and Thesis Deliverables

This folder contains the final B.Tech deliverables prepared for visual design and formatting. All technical claims are grounded in the YOG repository at `https://github.com/yog-AGuardrailSystem/yog_engine` (main `d671adb`, plus the CPU-only agent-security branch `553cd87`).

| File | Purpose |
|---|---|
| `YOG_Final_PPT_Content.md` | Complete 19-slide presentation content matching `Slides content.txt`: on-slide text, speaker notes, visual/layout instructions, chart/table specs, placeholders and source/claim checks. Includes a backup-slide list. |
| `YOG_BTech_Thesis_Draft.md` | Full thesis draft following `B.Tech Project Template.docx`: front matter, abstract, Chapters 1–6, HPAI Lab section, outreach/SDG sections, Harvard references, appendices. |
| `YOG_BTech_Thesis_Draft.docx` | Formatted Word version generated from the markdown draft (tables, headings, code blocks, highlighted placeholders, page-number footer). |
| `build_thesis_docx.py` | Rebuilds `YOG_BTech_Thesis_Draft.docx` from the markdown draft: `python presentation/build_thesis_docx.py`. |
| `CHATGPT_HANDOFF_PROMPT.md` | Ready-to-use instruction block for ChatGPT: repo URL, source-of-truth docs, verification commands, claim-grounding rules, placeholder rules, visual design and Word formatting instructions. |

## How to use

1. Open `CHATGPT_HANDOFF_PROMPT.md` and paste its prompt into ChatGPT together with the two content files (or give ChatGPT access to the repository).
2. Ask ChatGPT to verify every number against the repo files listed in the prompt, then produce the `.pptx` and final `.docx`.
3. Replace every `[[PLACEHOLDER: ...]]` item with confirmed details before submission:
   - team names, registration numbers, guide/mentor and group number;
   - HPAI Lab utilisation details and evidence (slides 11–12, thesis §4.7);
   - live demo recording / commit (slide 14, thesis appendix);
   - outreach route evidence — paper title, venue, authors, status, Paper ID/proof; IP/competition if applicable (slide 17, thesis §6.3 and appendix C).
4. Do not describe v1.0.0 as released/published, and do not turn offline agent-security results into live-LLM ASR claims. The repository contains a 1.0 ABI/interface freeze candidate and release dry-run; tag, package-index publication, external review and beta remain pending.

## Evidence baseline

- Main: `d671adb` (18 Dec 2026)
- Agent-security CPU benchmark branch: `feat/agent-security-cpu-bench` at `553cd87` (20 Dec 2026)
- Linux benchmark artifacts: commit `091f73c` (generated 30 Nov 2026)
- No v1.0.0 tag exists; only `v0.1.0-alpha.1`.
- The project is experimental, not production-ready; no formal proof, external security review, external beta users or package-index publication.
