---
name: print-coach-manual
description: Format Coach, learner, training-simulation, or NIO Academy manual Word documents (.docx) into print-ready A4 deliverables. Use when the user asks to remove watermarks, expose embedded spreadsheet/OLE tables as printable Word tables, convert text-only one-cell/one-column layout tables into normal paragraphs, normalize Blue Sky Noto typography, add NIO Academy header/footer, improve scoring tables, remove click-to-view spreadsheet prompts, clean numeric import artifacts, keep organization charts visible, and paginate by scenario/script/scoring-table task units without page-top blank lines.
---

# Print Coach Manual

Use this skill for Coach 手册、学员手册、模拟舱培训材料 and similar Word documents that must be directly printable without manual adjustment. Always output a new `.docx`; never overwrite the source.

## Core Workflow

1. Copy the input `.docx` into the workspace.
2. Inspect the document structure for watermarks, drawings, embedded Excel/OLE objects, tables, headers/footers, and page breaks.
3. Convert any embedded spreadsheet/OLE tables into real Word tables. For these manuals, use the high-fidelity extractor first so merged scoring-table cells keep their row/column alignment:

```bash
python scripts/extract_embedded_tables_hifi.py input.docx --out tables.docx
```

4. Delete prompts such as `点击图片可查看完整电子表格`; the printed document must expose all table details directly.
5. Run the bundled formatter on the extracted-table DOCX:

```bash
python scripts/format_print_coach_manual.py tables.docx --out output.docx
```

6. Manually or programmatically handle anything the scripts cannot infer, especially task-label mapping, organization-chart placement, profile-section layout, conversion of text-only layout tables into paragraphs, blank-line cleanup, and stricter unit pagination.
7. When inserting task-unit page breaks, prefer paragraph `pageBreakBefore` on the target heading/title paragraph. Do not leave standalone empty page-break paragraphs, because Word/WPS renders them as a blank line at the top of the new page.
8. Render or open the result with Word/WPS/LibreOffice when available. If rendering is unavailable, perform structural OOXML checks and tell the user visual QA was not completed.

## Page And Branding

- Page size: A4 portrait.
- Margins: Word/WPS moderate margins. Use approximately top/bottom `1.7 cm`, left/right `1.8 cm`; avoid cramped narrow margins.
- Header: add on every page.
  - Left: actual NIO Academy logo image when available; do not use typed text as a substitute if the logo image was provided.
  - Center: activity title, e.g. `摇光计划-能源 BO 赋能模拟舱`.
  - Right: blank unless the user asks otherwise.
- Footer: centered `当前页 / 总页数` using Word fields (`PAGE` and `NUMPAGES`), not hardcoded numbers.
- Remove all watermarks from headers, footers, and body.

## Typography And Paragraph Rhythm

- Font: default to `Blue Sky Noto Light`; use the closest available Blue Sky Noto variant if the exact font is missing.
- Body paragraphs: fixed line spacing around `18 pt`; before `0`; after `0.5 行`.
- Large text needs larger line spacing. Do not force all headings into 18 pt line spacing.
  - Document title: use visually appropriate large type, usually `16 pt` or above, with line spacing around `28 pt`.
  - Level 1 headings/scenario/script titles: line spacing around `25 pt`.
  - Level 2 headings: line spacing around `23 pt`.
  - Level 3 headings/captions: line spacing around `21 pt`.
  - Body: line spacing around `18 pt`.
  - Table text: smaller but readable, usually 9-10.5 pt with enough internal padding.
- Image-only paragraphs are an exception: never apply fixed 18 pt line spacing to an inline image paragraph. Use automatic/single spacing or enough line height, otherwise WPS/Word may clip the image into a thin strip.

## Content Preservation

- Preserve original prose. Do not summarize, abbreviate, or rewrite task content.
- When adding script labels, append task scope after the original script title, e.g. `Tom剧本（for 任务1、任务2）`; do not replace original content with shorthand.
- Remove low-readability PPT-like knowledge-point/simulation-introduction images when the user says they print unclearly. Preserve useful figures such as organization charts.
- Remove standalone pages or paragraphs that contain only `打分表` when they are not part of a real table/title.
- Remove empty/blank body paragraphs and empty table rows unless they are intentionally preserving space inside a real printable form.
- Profile/persona sections such as `核心人物画像与关系脉络` should read as normal text, not as one-cell tables. If source import puts each profile into a table solely for layout, convert it to ordinary paragraphs under the person name while preserving the original wording and field labels such as `所属部门`、`岗位`、`职责`、`管理范围`、`个人风格`、`与Tom的关系`.
- Convert any text-only one-cell or one-column layout tables into ordinary paragraphs when they have no meaningful row/column comparison. This includes dialogue quote boxes, persona/profile boxes, notes, and other shaded/bordered containers that merely frame prose. Preserve paragraph order, wording, and line breaks; remove the table border/shading container. Do not convert real data tables, scoring tables, forms, or any table whose columns/rows carry structure.
- Do not silently fix substantive wording or punctuation. If suspicious content appears, ask unless the user has already told you to ignore it.

## Tables

- All table content must be visible in the document and printable. Do not leave spreadsheet icons, OLE placeholders, or click-to-open objects as the only source of detail.
- Use real Word tables with fixed geometry only for genuinely tabular content. Avoid equal-width columns when content clearly differs.
- Do not keep layout-only text boxes as Word tables. A table with a single cell, or a single text column with no meaningful field/value comparison, should usually become normal paragraphs rather than a bordered/shaded box.
- For descriptive/text-heavy columns, allocate more width. For score columns or short numeric fields, keep columns narrow and consistent.
- For scoring tables:
  - Ensure `积极行为` and `消极行为` are aligned with their matching task row.
  - Keep score columns (`4`, `3`, `2`, `1`) equal width.
  - Give narrative columns much wider widths.
  - Preserve merged cells from the source spreadsheet using `gridSpan` and `vMerge` where needed.
  - Use a consistent table style across all scoring tables.
- For normal data tables:
  - Clean stray leading quote-like marks before slash numbers, e.g. `‘4 / 12 / 22` -> `4 / 12 / 22`.
  - Keep table captions with their tables. If only a caption or one/two table rows would remain at the bottom of a page, move the whole small table unit to the next page.
  - For long tables, repeat header rows and keep column order/widths consistent across pages.
  - Do not set fixed row heights that can clip text.
- Add enough cell padding so text is not pinned to borders. Center short values vertically; left-align narrative cells.

## Pagination

Insert page breaks by task unit:

- Each scenario/case start such as `情景1` / `情景一` / `案例2` / `案例3`.
- If a scenario title is absent, use the corresponding `案例故事（for全员）` as the start.
- Each role script title, e.g. `Tom剧本`, `Alex剧本`, `John剧本`, `Kane剧本`. Every person's script is its own unit and must start on a new page; do not let two scripts appear on the same page.
- Each scoring table/task sheet. `评分表1` and `评分表2` are separate units; later cases follow the same rule. Every judge/Coach scoring table must start on a new page; do not let two scoring tables appear on the same page or share a page with a preceding script/case section.
- Avoid arbitrary breaks inside a logical table unless the table is truly long. Prefer moving a small caption+table unit together.
- Implement new-page starts with `w:pageBreakBefore` on the heading/title paragraph whenever possible. Avoid a separate empty paragraph containing only `<w:br w:type="page"/>`; it creates an unwanted blank line at the top of the next page in Word/WPS.
- After any pagination pass, scan for empty page-break paragraphs and convert them to `pageBreakBefore` on the following non-empty paragraph, or remove them if they only split a heading from its immediate body.

## Organization Chart

- Put the editable title `组织结构图` above the chart, left-aligned.
- Put the chart below it, centered, visible, and printable.
- Keep the title, any spacer paragraph, and the chart together using keep-with-next/keep-lines.
- Keep the chart as inline or top/bottom wrapping; avoid floating/anchored settings that hide it behind text.
- If the chart appears as a thin line, inspect the image paragraph first: fixed line spacing is usually clipping the inline drawing.

## Validation Checklist

Before delivering:

- A4 portrait and moderate margins are set.
- Header has the NIO Academy logo image on the left and activity title centered.
- Footer uses `PAGE / NUMPAGES` fields.
- No watermarks remain.
- No `点击图片可查看完整电子表格` text remains.
- No standalone useless `打分表` pages remain.
- No unintended blank body paragraphs, page-top blank lines, standalone empty page-break paragraphs, or empty table rows remain.
- Persona/profile sections such as `核心人物画像与关系脉络` are normal text paragraphs, not layout-only tables.
- Text-only one-cell/one-column layout tables such as quote boxes, note boxes, or persona boxes have been converted to normal paragraphs unless they carry real row/column structure.
- Organization chart is visible and title is above it.
- Image paragraphs use automatic/single spacing, not fixed 18 pt.
- Embedded spreadsheet tables have been turned into real printable Word tables.
- Scoring tables have aligned behavior columns, equal score columns, wider narrative columns, and consistent styling.
- Numeric prefix artifacts before slash values are cleaned.
- Scenario/script/scoring-table page breaks follow the task-unit rules. Each person's script and each judge/Coach scoring table starts on its own page, without an extra blank line at the top of the new page.

## Script

Use the bundled script for deterministic baseline formatting:

```bash
python scripts/extract_embedded_tables_hifi.py input.docx --out tables.docx
python scripts/format_print_coach_manual.py tables.docx --out output.docx
```

Useful options:

- `--font "Blue Sky Noto Light"`: choose font family.
- `--activity-title "摇光计划-能源 BO 赋能模拟舱"`: header center text.
- `--logo /path/to/nio-logo.png`: add image logo in header left.
- `--keep-ppt-images`: keep low-readability intro images.
- `--no-pagination`: skip task-unit page breaks.
- `--aggressive-table-keep`: add extra keep constraints to reduce caption/table orphaning.
