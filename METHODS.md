# How Asha works

Asha is independent, nonpartisan and unaffiliated with government. It uses no AI service. Read the original before drawing a conclusion. An agenda lists plans. Minutes record what happened. A vote applies to a particular motion. A bill can change before becoming law.

## Collection and record identity

The collector reads official HTML, publicly linked meeting portals, CSV reports and selected PDF pages. It uses browser-rendered tabs for Burnsville and OCR for a scanned resolution title confirmed by the council file. It does not infer the vote from a scanned mark. The authenticated Minneapolis API is not used. Only configured origins are accepted for published links. The search covers selected metadata and summaries, not every document word. No extracted markup is rendered as HTML.

The export validates records before publication. A source failure leaves the preceding records in place. A new SHA-256 of normalized record fields appends an extraction version. A changed source file alone can reflect unrelated edits, especially in a directory. A changed excerpt with a changed source hash appears in Changed. Changes can also be due to extraction improvements. Bill comparisons show selected text, including amendment markers as extracted. Follow the original to inspect legal typography, tables and strikeouts.

## Data dictionary

|Field|Meaning|
|---|---|
|id|First 20 hex digits of a digest of jurisdiction, kind, link and applicable discriminator such as section, date or document number|
|place, body, kind, title|Jurisdiction, issuing body, record type and display title, sometimes shortened|
|date|ISO date in the publisher's calendar. Null when unresolved. It can be a meeting date, action date, source date or presentment date. It does not establish an effective date.|
|section, text, method|Locator, selected excerpt or normalized listing, extraction method|
|link, source|Original item and collection endpoint. For an index row, the source hash covers the index.|
|retrieved, documentHash, hash, version|UTC snapshot time, raw response or rendered DOM digest, normalized digest and sequence. Identical content retains the first retrieval time. Check Sources for later attempts.|
|group, authorIds, legId|Related file, bill, meeting or budget key and state directory identifiers. Authors can include companion authors as listed.|
|stage, amount, year|Financial basis, integer US cents and applicable year. Unknown amounts are omitted.|
|votes, outcome, rollSourceHash|Explicit responses, reported result and supplementary detail-page digest if matched. Minneapolis names use the directory surname within the selected council.|
|attempt, success, failed, count|Most recent check, most recent successful check, failed feed indicator and last successful result count. Saved history can span more dates.|

## Money and evidence

Contract text must start with “Authorizing a contract with” and give one dollar value after “in the amount of”. Multi-action and multi-amount rows are excluded. Sum cents once per act. Department charts compare separate rows. Do not add overlapping department totals. Levy comparisons reconcile the component sum to each certified total before computing the percentage change using the earlier year as denominator.

A proposed increase and the later change in certified totals describe different stages. Neither is a personal tax estimate. Related stories based on one original do not count as independent confirmation. Automated review checks selected amount differences within scope and source revisions. It cannot reliably identify changes in intent, implied commitments or all reused sources. Missing or unreachable documents do not establish removal.

Allowed classifications are Supported by available records, Contradicted by available records, Partially supported, Missing context, Insufficient evidence, Superseded by later information and Under review. Findings about individuals require human review through a pull request. No automated personal ratings or allegations are permitted.

## Privacy and corrections

Search runs locally. Asha has no analytics, advertising, account system or tracking cookie. Theme preference stays on the device. GitHub Pages and sites opened from source links can process requests under their own policies. Search terms and record IDs appear in URL fragments and may be shared if copied. Filters omit likely personal contact details and sensitive items but can miss context. Do not put private information into public issues.

[Request a correction](https://github.com/CakeRepository/asha-mn/issues/new) with the record URL and public source section. [Correction history](CORRECTIONS.md) and Git history track published corrections. For privacy issues, request redaction without repeating the material. Maintainers must remove exposed fields from all published versions and archives and evaluate repository history cleanup.


## Additional fields and source checks

- `motionHash` distinguishes separate roll calls on one file. `csvRow` counts logical rows including the header. `restricted` suppresses motion wording and `topic` is a keyword from the motion. Never infer how an unlisted member voted.
- `sequence` orders posted bill versions. `excerpt` marks a title-only comparison. A title can stay the same after substantive revisions.
- `term` links a saved directory extract. The directory hash covers the sorted UTF-8 JSON object for that city, using Python json.dumps with ensure_ascii=False and sort_keys=True. It cannot authenticate the full page.
- `entries` counts itemized state candidate committee expenditures included in the sum. The registration number and reporting year identify the committee group. Raw transactions stay outside Pages.
- Annual General Fund figures use reported thousands multiplied by 100,000 to store cents. Quarterly tables use dollars multiplied by 100. The displayed difference subtracts the final annual budget from annual actual spending in the same report.
- Index fields `sourceId` and `roster` refer to zero-based positions in `sources` and `rosters`. Detail partitions carry full source URLs and vote responses.

