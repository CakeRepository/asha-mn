import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Search,
  Moon,
  Sun,
  ArrowRight,
  ChevronRight,
  CalendarDays,
  Landmark,
  FileText,
  Vote,
  ScrollText,
  Wallet,
  Video,
  Activity,
  CircleCheck,
  ArrowUpRight,
  Link2,
  MapPin,
  Menu,
  X,
  Users,
  BookOpen,
  Scale,
  Clock3,
  GitCompareArrows,
} from "lucide-react";
import { diffWords } from "diff";
import { Capitol } from "./Capitol";
import "./style.css";
type Row = {
  id: string;
  title: string;
  place: string;
  date: string | null;
  body: string;
  kind: string;
  amount?: number;
  year?: string;
  stage?: string;
  group?: string;
  member?: string;
  members?: string[];
  position?: string;
  speaker?: string;
  version: number;
  outcome?: string;
  authors?: string[];
  changed?: boolean;
  authorIds?: string[];
  legId?: string;
  event?: string;
  snippet?: string;
  rollSourceHash?: string;
  path: string;
};
type Detail = Row & {
  votes?: Record<string, string>;
  link: string;
  source: string;
  section: string;
  text: string;
  retrieved: string;
  documentHash: string;
  hash: string;
  method: string;
  context?: string;
};
type Health = {
  place: string;
  label: string;
  url: string;
  success?: string;
  attempt: string;
  failed: number;
  status: string;
  count?: number;
  first?: string;
  last?: string;
};
type Data = { records: Row[]; places: string[]; updated: string };
const repo = "https://github.com/CakeRepository/asha-mn";
const today = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/Chicago",
}).format(new Date());
const money = (n: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: n % 100 ? 2 : 0,
  }).format(n / 100);
const date = (s?: string | null) =>
  s
    ? new Date(s.slice(0, 10) + "T12:00").toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "Date unavailable";
const stamp = (s?: string) =>
  s
    ? new Date(s).toLocaleString("en-US", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Data unavailable";
const nav = [
  "Home",
  "Records",
  "Money",
  "Votes",
  "Officials",
  "Evidence",
  "Sources",
];
const icons: Record<string, typeof Vote> = {
  Vote,
  Official: Users,
  Agenda: CalendarDays,
  Meeting: CalendarDays,
  Contract: Wallet,
  Department: Wallet,
  Budget: Wallet,
  Video,
  Ordinance: ScrollText,
  Resolution: ScrollText,
  "Session law": Landmark,
  Bill: BookOpen,
  Statement: Scale,
};
const types: Record<string, string[]> = {
  Money: ["Contract", "Department", "Budget", "Levy", "Proposal"],
  Officials: ["Official"],
  Votes: ["Vote"],
  Evidence: ["Statement", "Finding", "Audit", "Proposal", "Milestone"],
  Decisions: ["Contract", "Ordinance", "Resolution"],
  Legislation: [
    "Bill",
    "Session law",
    "Ordinance",
    "Resolution",
    "Bill version",
  ],
  Meetings: ["Meeting", "Video", "Agenda", "Minutes"],
};
const path = (p: string, place = "", q = "", kind = "") =>
  "#" +
  p +
  "?" +
  new URLSearchParams({
    ...(place && { place }),
    ...(q && { q }),
    ...(kind && { kind }),
  });
const record = (r: Row) => "#record/" + r.id;
const unique = (v: string[]) => [...new Set(v)].sort();
const cache = new Map<string, Promise<any>>();
function load<T>(file: string): Promise<T> {
  if (!cache.has(file))
    cache.set(
      file,
      fetch("./data/" + file).then((x) => {
        if (!x.ok) throw Error();
        return x.json();
      }),
    );
  return cache.get(file)!;
}
function useFile<T>(file: string) {
  const [v, set] = useState<T | null | false>(null);
  useEffect(() => {
    let live = true;
    load<T>(file)
      .then((x) => live && set(x))
      .catch(() => live && set(false));
    return () => {
      live = false;
    };
  }, [file]);
  return v;
}
function Empty({
  children = "Data unavailable",
}: {
  children?: React.ReactNode;
}) {
  return <p className="empty">{children}</p>;
}
function Logo() {
  return (
    <a className="logo" href="#Home">
      <img src="./sun.svg" alt="" />
      Asha
    </a>
  );
}
function SearchBox({
  place,
  q = "",
  page = "Records",
}: {
  place: string;
  q?: string;
  page?: string;
}) {
  return (
    <form
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        location.hash = path(
          page,
          place,
          String(new FormData(e.currentTarget).get("q")).trim(),
        );
      }}
    >
      <Search aria-hidden />
      <input
        name="q"
        type="search"
        aria-label="Search public records"
        defaultValue={q}
        placeholder="Search public records…"
      />
      <button>
        Search <ArrowRight size={17} />
      </button>
    </form>
  );
}
function Rows({ rows, limit = 12 }: { rows: Row[]; limit?: number }) {
  const [n, set] = useState(limit);
  return rows.length ? (
    <>
      {rows.slice(0, n).map((r) => {
        const Icon = icons[r.kind] || FileText;
        return (
          <a className="row" key={r.id} href={record(r)}>
            <span className={"icon " + r.kind}>
              <Icon size={21} />
            </span>
            <span className="grow min-w-0">
              <span className="meta">
                {r.place} <i /> {r.kind}
                {r.stage && " · " + r.year + " " + r.stage}
                {r.outcome && " · " + r.outcome}
              </span>
              <strong>{r.title}</strong>
              {r.kind === "Vote" && r.snippet && (
                <small className="block mt-1">{r.snippet}</small>
              )}
              {r.position && <small>{r.position}</small>}
            </span>
            <span className="right">
              {r.amount != null && <b>{money(r.amount)}</b>}
              {r.date && <time>{date(r.date)}</time>}
            </span>
            <ChevronRight size={17} />
          </a>
        );
      })}
      {n < rows.length && (
        <button className="more" onClick={() => set(n + 25)}>
          Show more records
        </button>
      )}
    </>
  ) : (
    <Empty />
  );
}
function Cities({
  places,
  city,
  page,
}: {
  places: string[];
  city: string;
  page: string;
}) {
  return (
    <div className="cities" aria-label="Jurisdiction">
      {["", ...places].map((p) => (
        <a
          key={p}
          aria-current={city === p ? "true" : undefined}
          href={path(page, p)}
        >
          {!p && <MapPin size={16} />}
          {p || "All jurisdictions"}
        </a>
      ))}
    </div>
  );
}
function Findings({ rows }: { rows: Row[] }) {
  const data = useFile<{
    comparisons: { ids: string[]; proposed: string; growth: string }[];
    reviewed: {
      statement: string;
      status: string;
      support: string[];
      conflicts: string[];
      later: string[];
      review: string;
    }[];
  }>("evidence.json");
  if (!data)
    return (
      <Empty>{data === null ? "Loading evidence…" : "Data unavailable"}</Empty>
    );
  const find = (id: string) => rows.find((r) => r.id === id);
  const reviewed = data.reviewed.filter((f) => find(f.statement));
  return (
    <>
      {data.comparisons.map((c) => {
        const [p, a, b] = c.ids.map(find);
        if (!p || !a || !b) return null;
        return (
          <div className="panel p-5 my-5" key={p.id}>
            <div className="meta">Minneapolis · Proposal and outcome</div>
            <h3>How did the property tax levy change?</h3>
            <p>
              The city proposed a <a href={record(p)}>{c.proposed}% increase</a>
              . The certified levy grew by <a href={record(b)}>{c.growth}%</a>{" "}
              from the prior year. A levy is the total tax the city asks
              property owners to pay. Your own bill may change by a different
              amount.
            </p>
            <details>
              <summary>Check the math and read the records</summary>
              <p>
                Subtract the earlier total from the later total. Divide by the
                earlier total and multiply by 100. These are the totals on page
                2 of each resolution. The proposal came before the votes.
              </p>
              <Rows rows={[p, a, b]} />
            </details>
            <a href={record(p)}>
              Follow the budget timeline <ArrowRight size={16} />
            </a>
          </div>
        );
      })}
      {reviewed.map((f) => (
        <section key={f.statement}>
          <h3>{f.status}</h3>
          {[
            ["Statement", [f.statement]],
            ["Supporting records", f.support],
            ["Conflicting records", f.conflicts],
            ["Later developments", f.later],
          ].map(([label, ids]) => (
            <div key={String(label)}>
              <h3>{label}</h3>
              <Rows
                rows={(ids as string[]).map(find).filter((x): x is Row => !!x)}
              />
            </div>
          ))}
          <a href={f.review}>Human review ↗</a>
        </section>
      ))}
      {!reviewed.length && <p>Interpretive findings · Insufficient evidence</p>}
    </>
  );
}
function Home({ rows, place }: { rows: Row[]; place: string }) {
  const [tab, set] = useState("All records");
  const past = rows.filter((r) => r.date && r.date <= today);
  const upcoming = rows
    .filter(
      (r) =>
        r.date && r.date >= today && ["Agenda", "Meeting"].includes(r.kind),
    )
    .reverse();
  const feed =
    tab === "Changed"
      ? rows.filter((r) => r.changed)
      : past.filter((r) => !types[tab] || types[tab].includes(r.kind));
  return (
    <>
      <div className="gridMain">
        <section>
          <div className="head">
            <h2>{place || "Recent activity"}</h2>
            <a href={path("Records", place)}>
              View all <ArrowRight size={16} />
            </a>
          </div>
          <div className="panel">
            <div className="tabs">
              {[
                "All records",
                "Decisions",
                "Money",
                "Legislation",
                "Changed",
              ].map((t) => (
                <button aria-pressed={tab === t} onClick={() => set(t)} key={t}>
                  {t}
                </button>
              ))}
            </div>
            <Rows key={tab} rows={feed} limit={7} />
          </div>
        </section>
        <aside>
          <h2>Upcoming meetings</h2>
          <div className="panel">
            {upcoming.length ? (
              upcoming.slice(0, 4).map((r) => (
                <a className="event" key={r.id} href={record(r)}>
                  <span className="cal">
                    {date(r.date).slice(0, 3)}
                    <b>{Number(r.date!.slice(8))}</b>
                  </span>
                  <span className="grow">
                    <small>{r.place}</small>
                    <strong>{r.title.replace(/ agenda$/, "")}</strong>
                  </span>
                  <ChevronRight size={16} />
                </a>
              ))
            ) : (
              <Empty />
            )}
            <a className="footlink" href={path("Meetings", place)}>
              <CalendarDays size={17} /> Meeting calendar{" "}
              <ArrowRight size={16} />
            </a>
          </div>
          <div className="panel coverage">
            <h3>
              <Activity size={20} /> Data coverage
            </h3>
            <p>
              Only selected records are included. Check which sources were
              reached and what’s missing.
            </p>
            <a href={path("Sources", place)}>
              Check sources <ArrowRight size={16} />
            </a>
          </div>
        </aside>
      </div>
      <h2 className="mt-9">Explore {place || "Minnesota"}</h2>
      <div className="tiles">
        {[
          "Officials",
          "Decisions",
          "Money",
          "Votes",
          "Evidence",
          "Compare",
        ].map((p) => (
          <a className="panel" key={p} href={path(p, place)}>
            {p}
            <ArrowRight size={18} />
          </a>
        ))}
      </div>
      {place && (
        <>
          <h3>Government bodies in this collection</h3>
          <div className="cities">
            {unique(rows.map((r) => r.body)).map((b) => (
              <a key={b} href={path("Records", place, b)}>
                {b}
              </a>
            ))}
          </div>
        </>
      )}
      <Findings rows={rows} />
      <div className="head mt-9">
        <h2>Statements and findings</h2>
        <a href={path("Evidence", place)}>
          View evidence <ArrowRight size={16} />
        </a>
      </div>
      <div className="panel">
        <Rows
          rows={rows.filter((r) => ["Statement", "Finding"].includes(r.kind))}
          limit={3}
        />
      </div>
    </>
  );
}
function Explorer({
  rows,
  page,
  place,
  q,
  initial,
}: {
  rows: Row[];
  page: string;
  place: string;
  q: string;
  initial: string;
}) {
  const [kind, set] = useState(initial),
    [year, setY] = useState(""),
    [filter, setF] = useState(""),
    [sort, setSort] = useState(false);
  const base = rows.filter(
    (r) =>
      (!types[page] || types[page].includes(r.kind)) &&
      q
        .toLowerCase()
        .split(/\s+/)
        .every((w) =>
          [
            r.title,
            r.snippet,
            r.place,
            r.body,
            r.kind,
            r.position,
            r.year,
            r.stage,
            r.speaker,
            r.group,
            r.authors?.join(" "),
            r.members?.join(" "),
            r.outcome,
          ]
            .join(" ")
            .toLowerCase()
            .includes(w),
        ),
  );
  const data = base.filter(
    (r) =>
      (!kind || kind === r.kind) &&
      (!year || (r.year || r.date || "").startsWith(year)) &&
      (!filter || filter === r.stage || r.members?.includes(filter)),
  );
  if (page === "Meetings" && !sort)
    data.sort(
      (a, b) =>
        Number(b.date! >= today) - Number(a.date! >= today) ||
        (a.date! >= today
          ? a.date!.localeCompare(b.date!)
          : b.date!.localeCompare(a.date!)),
    );
  if (page === "Officials") data.sort((a, b) => a.title.localeCompare(b.title));
  if (sort) data.reverse();
  const select = (
    label: string,
    value: string,
    change: (s: string) => void,
    options: string[],
  ) => (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => change(e.target.value)}
    >
      <option value="">{label}</option>
      {unique(options.filter(Boolean)).map((v) => (
        <option key={v}>{v}</option>
      ))}
    </select>
  );
  return (
    <>
      <h1>
        {page === "Records"
          ? "Public records"
          : page === "Meetings"
            ? "Meeting calendar"
            : page === "Evidence"
              ? "Claims and evidence"
              : page}
      </h1>
      {["Records", "Officials", "Money", "Votes"].includes(page) && (
        <SearchBox place={place} q={q} page={page} />
      )}
      {page === "Money" && (
        <p>
          Authorized contracts show what the council allowed. Actual expenses
          show past spending. Adopted budgets show plans. Department figures
          come from one budget book and can overlap.
        </p>
      )}
      {page === "Votes" && (
        <p>
          Selected Minneapolis roll calls. Open a motion to see how each member
          voted.
        </p>
      )}
      {page === "Evidence" && (
        <>
          <p>
            Read the original statement and audit findings. Personal claims need
            human review. A difference alone does not show intent.
          </p>
          <a href={path("Compare", place)}>
            Compare bill text <ArrowRight size={16} />
          </a>
          <Findings rows={rows} />
        </>
      )}
      <div className="filters">
        {select(
          "All types",
          kind,
          set,
          base.map((r) => r.kind),
        )}
        {select(
          "All years",
          year,
          setY,
          base.map((r) => r.year || r.date?.slice(0, 4) || ""),
        )}
        {page === "Money" &&
          select(
            "All stages",
            filter,
            setF,
            base.map((r) => r.stage || ""),
          )}
        {page === "Votes" &&
          select(
            "All members",
            filter,
            setF,
            base.flatMap((r) => r.members || []),
          )}
        <button onClick={() => setSort(!sort)}>
          {page === "Meetings" && !sort
            ? "Upcoming first"
            : page === "Officials"
              ? sort
                ? "Z to A"
                : "A to Z"
              : sort
                ? "Oldest first"
                : "Newest first"}
        </button>
      </div>
      {page === "Money" && <Money rows={data} />}
      {data.length > 0 && (
        <a
          href="#list"
          onClick={(e) => {
            e.preventDefault();
            document.getElementById("list")?.scrollIntoView();
          }}
        >
          {data.length.toLocaleString()} matching records ↓
        </a>
      )}
      <div id="list" className="panel mt-4">
        <Rows key={[year, filter, kind, sort].join()} rows={data} />
      </div>
    </>
  );
}
function Money({ rows }: { rows: Row[] }) {
  const contracts = rows.filter((r) => r.stage === "Authorized");
  const [open, set] = useState(false);
  const chart = rows
    .filter((r) => r.amount != null)
    .sort((a, b) => b.amount! - a.amount!);
  return (
    <>
      {contracts.length > 0 && (
        <div className="panel p-5 mb-5">
          <button aria-expanded={open} onClick={() => set(!open)}>
            Selected contract approvals ·{" "}
            {money(contracts.reduce((n, r) => n + r.amount!, 0))}{" "}
            <ChevronRight size={16} />
          </button>
          {open && <Rows rows={contracts} />}
        </div>
      )}
      {chart.length > 0 && (
        <details className="panel p-5 mb-6">
          <summary>Compare amounts by year and stage</summary>
          {chart.map((r) => (
            <a key={r.id} className="bar" href={record(r)}>
              <span>
                {r.title} · {r.year} {r.stage}
              </span>
              <b>{money(r.amount!)}</b>
              <i
                style={{
                  width: (100 * r.amount!) / (chart[0].amount! || 1) + "%",
                }}
              />
            </a>
          ))}
        </details>
      )}
    </>
  );
}
function Compare({ a, b }: { a: Detail; b: Detail }) {
  const parts = diffWords(a.text, b.text);
  const changes = parts
    .filter((x) => x.added || x.removed)
    .map((x) => x.value)
    .join(" ");
  return (
    <section>
      <h3>Document comparison</h3>
      <p>
        <a href={a.link}>Earlier text ↗</a> · <a href={b.link}>Later text ↗</a>
      </p>
      <p>Removed words are crossed out. Added words are underlined.</p>
      {[
        /\$|dollars/i,
        /deadline|effective|days|20\d\d/i,
        /must|shall|required/i,
        /recommend/i,
      ].map(
        (re, i) =>
          re.test(changes) && (
            <span className="tag" key={i}>
              {["Money", "Dates", "Requirements", "Recommendations"][i]}
            </span>
          ),
      )}
      <div
        className="excerpt"
        tabIndex={0}
        role="region"
        aria-label="Changes in the text"
      >
        {parts.map((x, i) =>
          x.added ? (
            <ins key={i}>{x.value}</ins>
          ) : x.removed ? (
            <del key={i}>{x.value}</del>
          ) : (
            x.value
          ),
        )}
      </div>
    </section>
  );
}
function Versions({ rows }: { rows: Row[] }) {
  const pairs = unique(
    rows.filter((r) => r.kind === "Bill version").map((r) => r.group!),
  )
    .map((g) => rows.filter((r) => r.group === g && r.kind === "Bill version"))
    .filter((rs) => rs.length >= 2);
  const [i, set] = useState(0);
  const docs = useFile<Record<string, Detail[]>>(
    pairs[0]?.[0].path || "index.json",
  );
  if (!pairs.length) return <Empty>Insufficient evidence</Empty>;
  const [a, b] = pairs[i]
    .map((r) => docs && docs[r.id].at(-1))
    .sort(
      (a, b) =>
        Number(!!b && b.title.includes("Introduction")) -
        Number(!!a && a.title.includes("Introduction")),
    );
  return (
    <>
      <h1>Compare bills</h1>
      <select aria-label="Bill" onChange={(e) => set(Number(e.target.value))}>
        {pairs.map(([r], n) => (
          <option key={r.id} value={n}>
            {r.title.split(" ").slice(0, 2).join(" ")}
          </option>
        ))}
      </select>
      {a && b && (
        <>
          <Rows rows={[a, b]} />
          <Compare a={a} b={b} />
        </>
      )}
    </>
  );
}

function RecordPage({ r, rows }: { r: Row; rows: Row[] }) {
  const data = useFile<Record<string, Detail[]>>(r.path);
  const [copy, set] = useState("Copy link");
  if (!data)
    return (
      <Empty>{data === null ? "Loading record…" : "Data unavailable"}</Empty>
    );
  const history = data[r.id],
    d = history?.at(-1);
  if (!d) return <Empty />;
  const votes = rows.filter(
    (x) => x.kind === "Vote" && r.member && x.members?.includes(r.member),
  );
  const related = rows
    .filter(
      (x) =>
        x.id !== r.id &&
        r.place === x.place &&
        ((r.group && x.group === r.group) ||
          (r.legId && x.authorIds?.includes(r.legId)) ||
          (x.legId && r.authorIds?.includes(x.legId)) ||
          (r.group === "budget2027" && x.group === "2026-00942") ||
          (x.group === "budget2027" && r.group === "2026-00942") ||
          x.group === r.id ||
          r.group === x.id ||
          (r.kind === "Department" &&
            x.kind === "Department" &&
            r.title === x.title) ||
          (r.member && x.authors?.includes(r.member)) ||
          (r.kind === "Vote" && x.date === r.date && x.kind === "Minutes") ||
          (r.kind === "Finding" && x.kind === "Audit" && x.date === r.date)),
    )
    .filter(
      (x) =>
        r.kind !== "Department" || x.title === r.title || x.kind === "Budget",
    )
    .reverse();
  const dateLabel: Record<string, string> = {
    "Session law": "Presented to governor",
    Bill: "First listed action",
    Department: "Budget cover date",
    Budget: "Budget cover date",
    Contract: "Passage date",
    Resolution: "Passage date",
    Ordinance: "Passage date",
    Audit: "Release date",
    Finding: "Audit release",
    Levy: "Passage date",
    Proposal: "News release",
    Milestone: "Action date",
    Statement: "News release",
  };
  return (
    <article>
      <a href={path("Home", r.place)}>← {r.place}</a>
      <div className="panel article">
        <div className="meta">
          {r.kind} <i /> {r.body}
        </div>
        <h1>{r.title}</h1>
        {r.date && (
          <p>
            {dateLabel[r.kind] || "Meeting date"} · {date(r.date)}
          </p>
        )}
        {r.amount != null && (
          <>
            <h2>
              {money(r.amount)} · {r.year} {r.stage}
            </h2>
            <p>
              {r.stage === "Certified levy"
                ? "Total assessed for the funds listed in the resolution. This does not measure spending."
                : r.stage === "Authorized"
                  ? "The council allowed this contract. A payment record would show what was paid."
                  : r.stage === "Actual"
                    ? "Reported expenses in the budget book."
                    : "The city’s spending plan for this department."}
            </p>
          </>
        )}
        {r.kind === "Official" && (
          <>
            <h2>{r.position}</h2>
            <p>Term dates and statements · Data unavailable</p>
          </>
        )}
        {r.speaker && (
          <>
            <h2>{r.speaker}</h2>
            <p>{d.context}</p>
            <p>
              Under review · The timeline below links the proposal to later
              votes. No personal finding has been published.
            </p>
          </>
        )}
        {r.outcome && <h2>Motion · {r.outcome}</h2>}
        <div
          className="excerpt"
          tabIndex={0}
          role="region"
          aria-label="Record excerpt"
        >
          {d.text}
        </div>
        {d.votes && (
          <>
            <h3>Recorded votes</h3>
            <p>{d.event}</p>
            <p>
              {d.rollSourceHash
                ? "From the item’s roll call, checked against the bulk export."
                : "Partial bulk export. Some names may be missing."}{" "}
              Missing names give no information about a member’s vote.
            </p>
            <div className="roll">
              {Object.entries(d.votes).map(([name, v]) => {
                const person = rows.find(
                  (x) => x.member === name && x.place === r.place,
                );
                return (
                  <div key={name}>
                    {person ? (
                      <a href={record(person)}>{person.title}</a>
                    ) : (
                      name
                    )}
                    <b>{v}</b>
                  </div>
                );
              })}
            </div>
          </>
        )}
        <div className="actions">
          {r.kind === "Levy" && (
            <a href={repo + "/releases/tag/records-2026-12-31"}>
              Archived PDFs ↗
            </a>
          )}
          <a className="primary" href={d.link}>
            Open original <ArrowUpRight size={16} />
          </a>
          <button
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(location.href);
                set("Link copied");
              } catch {
                set(location.href);
              }
            }}
          >
            <Link2 size={17} />
            {copy}
          </button>
        </div>
        <details>
          <summary>Source and document history · Version {d.version}</summary>
          {history.map((x) => (
            <div className="proof" key={x.hash}>
              <a href={x.source}>{x.method} source ↗</a> · {x.section}
              <p>
                Retrieved {stamp(x.retrieved)} · Automatically extracted,
                pending human verification
              </p>
              <p>
                SHA-256 of source
                <br />
                {x.documentHash}
                {x.rollSourceHash && (
                  <>
                    <br />
                    Item page SHA-256
                    <br />
                    {x.rollSourceHash}
                  </>
                )}
              </p>
              <p>
                SHA-256 of record
                <br />
                {x.hash}
              </p>
            </div>
          ))}
        </details>
        {history.length > 1 && !r.changed && (
          <p>
            Extraction history includes updates to metadata or vote coverage. No
            change to the quoted text was detected.
          </p>
        )}
        {r.changed && <Compare a={history[history.length - 2]} b={d} />}
        {r.kind === "Bill version" && (
          <a href="#Compare">
            Compare bill versions <GitCompareArrows size={16} />
          </a>
        )}
        {r.kind === "Official" && (
          <>
            <h3>Selected voting history</h3>
            <Rows rows={votes} />
          </>
        )}
        {related.length > 0 && (
          <>
            <h3>Related records · Timeline</h3>
            <Rows rows={related} limit={24} />
          </>
        )}
      </div>
      <a
        href={
          repo +
          "/issues/new?title=" +
          encodeURIComponent("Correction for " + r.id) +
          "&body=" +
          encodeURIComponent(location.href)
        }
      >
        Report an error ↗
      </a>
    </article>
  );
}
function Sources({ city, rows }: { city: string; rows: Row[] }) {
  const data = useFile<Health[]>("health.json");
  const entries =
    data &&
    data
      .filter((x) => !city || x.place === city)
      .sort((a, b) => b.failed - a.failed);
  return (
    <>
      <h1>Source health</h1>
      <p>
        Coverage is partial. Dates show the earliest and latest records
        returned, with gaps possible. A successful check can include an
        unchanged source. Counts below open the source’s saved records.
      </p>
      <a href={repo + "/blob/main/COVERAGE.md"}>Coverage and gaps ↗</a>
      {entries ? (
        entries.map((x) => (
          <details className="panel source" key={x.url}>
            <summary>
              {x.place} · {x.label} — {x.status}
            </summary>
            <p>
              <a href={x.url}>{x.url}</a>
            </p>
            <p>
              Last attempt {stamp(x.attempt)}
              <br />
              Last success {stamp(x.success)}
              <br />
              {x.first
                ? date(x.first) + " — " + date(x.last)
                : "Dates unavailable"}{" "}
              · Failed requests or extractions {x.failed}
            </p>
            <SourceRows url={x.url} rows={rows} />
          </details>
        ))
      ) : (
        <Empty />
      )}
    </>
  );
}
function SourceRows({ url, rows }: { url: string; rows: Row[] }) {
  const matches = rows.filter(
    (r) => (r as Row & { sourceKey: string }).sourceKey === url,
  );
  return (
    <details>
      <summary>{matches.length || "No"} saved records</summary>
      <Rows rows={matches} />
    </details>
  );
}
function App({ data }: { data: Data }) {
  const [hash, route] = useState(location.hash),
    [menu, toggle] = useState(false),
    [dark, theme] = useState(localStorage.theme === "dark");
  useEffect(() => {
    const go = () => {
      route(location.hash);
      toggle(false);
      window.scrollTo(0, 0);
      document.querySelector("main")?.focus();
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  const [part, params] = hash.slice(1).split("?"),
    [page = "Home", id] = (part || "Home").split("/");
  const query = new URLSearchParams(params),
    city = query.get("place") || "",
    q = query.get("q") || "";
  const rows = data.records.filter((r) => !city || r.place === city),
    r = rows.find((x) => x.id === id);
  useEffect(() => {
    document.title = (r?.title || page) + " · Asha Minnesota";
  }, [hash]);
  return (
    <>
      <a
        className="skip"
        href="#content"
        onClick={(e) => {
          e.preventDefault();
          document.querySelector("main")?.focus();
        }}
      >
        Skip to content
      </a>
      <header>
        <div className="wrap top">
          <Logo />
          <nav className={menu ? "show" : ""}>
            {nav.map((p) => (
              <a
                key={p}
                aria-current={p === page ? "page" : undefined}
                href={path(p, city)}
              >
                {p}
              </a>
            ))}
          </nav>
          <button
            className="theme"
            aria-label={dark ? "Light mode" : "Dark mode"}
            onClick={() => theme(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </button>
          <button
            className="menu"
            aria-label="Menu"
            aria-expanded={menu}
            onClick={() => toggle(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      <main tabIndex={-1} id="content" key={hash}>
        {page === "Home" && (
          <div className="hero">
            <div className="wrap">
              <Capitol />
              <div className="copy">
                <div className="eyebrow">
                  <span />
                  MINNESOTA PUBLIC RECORDS
                </div>
                <h1>
                  Government in plain sight<span>.</span>
                </h1>
                <p>
                  Explore local decisions, public spending, and votes in
                  Minnesota.
                </p>
                <SearchBox place={city} />
              </div>
            </div>
          </div>
        )}
        <div className="wrap body">
          {page !== "record" && (
            <Cities city={city} places={data.places} page={page} />
          )}
          {page === "Home" ? (
            <Home rows={rows} place={city} />
          ) : page === "record" ? (
            r ? (
              <RecordPage r={r} rows={rows} />
            ) : (
              <Empty />
            )
          ) : page === "Sources" ? (
            <Sources rows={rows} city={city} />
          ) : page === "Compare" ? (
            <Versions rows={rows} />
          ) : (
            <Explorer
              rows={rows}
              place={city}
              page={page}
              q={q}
              initial={query.get("kind") || ""}
            />
          )}
        </div>
      </main>
      <footer>
        <div className="wrap">
          <Logo />
          <p>
            Independent and nonpartisan. Unaffiliated with government agencies.
            <br />
            Last collection attempt {stamp(data.updated)}
          </p>
          <div className="flex gap-5 flex-wrap">
            <a href={repo + "/blob/main/METHODS.md"}>Methods & privacy</a>
            <a href={repo}>Source code</a>
            <a href={repo + "/issues/new"}>Report an error</a>
          </div>
        </div>
      </footer>
    </>
  );
}
const root = createRoot(document.getElementById("root")!);
load<Data>("index.json")
  .then((data) => root.render(<App data={data} />))
  .catch(() =>
    root.render(<Empty>Source temporarily unavailable. Please reload.</Empty>),
  );
