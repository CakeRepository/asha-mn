# What is included

[Record counts and dates](REPORT.md) · [Live source health](https://cakerepository.github.io/asha-mn/#Sources) · [Starting points checked](sources.txt)

The launch run attempted January 1 through December 31, 2026 in Minnesota time, plus posted upcoming dates. A few earlier sources explain current bills or the 2026 budget. A row can represent a meeting listing, a vote, a profile or a single department and fiscal year. Multiple rows can come from one document. Earliest and latest dates do not establish continuous coverage.

|Area|Sources and selection|Gaps|
|---|---|---|
|Minnesota|[Legislators](https://www.leg.mn.gov/leg/legislators), [regular session](https://www.revisor.mn.gov/laws/2026/0/), linked bill status and selected versions, [auditor releases](https://www.auditor.leg.state.mn.us/) and findings from one agriculture audit|Bills limited to the session law index. The first listed action can predate the session year. Only the first four multi-version bills are attempted for comparison. SF2511's later version was excluded by the text safety filter. No complete amendment, committee, state roll-call or audit corpus. Term dates unavailable. The [campaign report list](https://cfb.mn.gov/reports/current-lists/#/candidate-reports/all/) returned no rows during browser discovery. The state portal presented a challenge.|
|Burnsville|[CivicWeb](https://burnsville.civicweb.net/Portal/MeetingInformation.aspx?type=16) regular council listing, members, agenda and minutes tabs|Schedule includes notices. Some meetings lack minutes. City government and AgendaCenter starting paths returned 404. Tab links carry metadata only.|
|Savage|[Public TV galleries](https://savagetv.cityofsavage.com/internetchannel/) for council and commissions|Only dates in labeled show titles, including upcoming listings. A past listing does not guarantee playable video. No transcripts or motion extraction. Main site returned 403 and the TV root led to sign-in.|
|Shakopee|[Granicus](https://shakopeemn.granicus.com/ViewPublisher.php?view_id=1) meeting rows with agenda or minutes viewer links|Some links use Google viewer. Some meetings have only agendas. The city starting page returned 403. No private citizen testimony or attached packets indexed.|
|Minneapolis|[Council calendar](https://lims.minneapolismn.gov/city-council/meetings), [members](https://www.minneapolismn.gov/government/city-council/members/), public CSV reports and item pages, [budget](https://www.minneapolismn.gov/government/budget/), [2027 budget file](https://lims.minneapolismn.gov/file/2026-00942) and [budget address](https://www.minneapolismn.gov/news/2026/august/2027-budget/)|The 2027 calendar filter initially yielded no linked agendas. The registered API requires a token. Coverage uses public reports. Only selected contract language, appropriation, levy, climate, code and budget decisions qualify. Membership and recorded votes can change. Missing names never indicate a vote or absence.|

## Reading the results

- In the launch snapshot 60 of 71 Minneapolis roll calls list 13 names. Other lists are partial. CSV rows are grouped by date, file, subject, action and result. An item table supplements the export only when the motion, date, result and every overlapping vote agree. A missing person has no recorded vote here.
- Contract totals use only single-amount authorizations matching the documented wording. Department actuals are 2023 and 2024 figures in the adopted budget book. Plans cover 2025 and 2026. They cannot show 2026 actual spending. Broader procurement, vendor payments, independent financial reports and campaign finance are incomplete or unavailable.
- Cross-city official directories, terms, local ordinances, budgets, full-text meeting archives, press and statements remain uneven. Interpretive findings require reviewed evidence. A schedule is not proof that a meeting occurred.
- The live dashboard covers configured feeds. Discovery failures are documented here separately. Access restrictions were left in place. Link checks verify HTTP responses. A viewer response does not certify document completeness.


## Hosted collector limitation

During the first all-jurisdiction Actions run, Minneapolis LIMS returned HTTP 403 to the hosted runner for calendar, reports, file and budget requests. These sources had been retrieved from the local collector during initial population. The last successful snapshots remain searchable. See Sources for the most recent result. A maintainer can refresh through ordinary public access when available with `python collect.py --city Minneapolis`, verify the data and submit a reviewed update. Do not route around restrictions or use private credentials in the site.
