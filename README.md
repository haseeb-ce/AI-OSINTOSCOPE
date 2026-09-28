# SNOOP

Hey! SNOOP is a tool that helps you research someone's public footprint and
keeps track of everything it finds, with receipts. Give it a name and it
starts searching right away, reads the pages that look promising, follows
whatever those pages point to, checks public accounts that might belong to
that person, and saves all of it (plus what's left to look into) as one case
you can pick back up later.

It's built for things like checking your own public footprint, running a
privacy audit with someone's permission, or a clearly labeled demo with fake
data. It won't dig up leaked passwords, try to break into accounts, track
someone's real time location, get around access controls, or go hunting for
secrets. That stuff is off the table on purpose.

SNOOP keeps three things separate that people often mix up:

1. Relevance: is this result even worth looking into.
2. Identity membership: could this account actually belong to the person.
3. Ownership confidence: does the evidence really back that up.

If an account has no display name, that just means we don't have enough info
yet, not that it's a mismatch. A search snippet is just a lead until SNOOP
actually reads the real page. And evidence scores are there to help you
prioritize, not to claim proof.

Want the full rundown on exact name filtering, guided rounds, model setup, and
a recording walkthrough? Check out [the guided investigation guide](RECORDING_GUIDE.md).

```text
snoop "Theo Lindqvist" --exact-name --guided --mode deep
snoop talk --case last
snoop briefing --case last
```

The web app has checkboxes for matching an exact full name and running a
guided investigation. Names that clearly don't match get excluded, and
unknown names just stay unresolved instead of being guessed at. When you
answer a guided question, it picks up the same case and lines up real
follow up work. The briefing screen shows you what was actually covered,
what's backed by a source, how much budget got used, what questions are
still open, and what's left in the queue.

## Setting it up for development

You'll need Python 3.11 or newer. Do an editable install so the `snoop`
command actually runs the files you're editing instead of some older cached
version.

Linux or macOS:

```bash
git clone https://github.com/whoamitang/snoop.git
cd snoop
python3 -m venv venv
. venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
snoop doctor
```

Windows PowerShell:

```powershell
git clone https://github.com/whoamitang/snoop.git
Set-Location snoop
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
snoop doctor
```

`snoop doctor` shows you the SNOOP version you're running, which Python it's
using, where the package loaded from, your config locations, where your
cases are saved, whether optional extras are installed, and whether your
search providers are ready to go. It never prints any of your actual secret
values. If the running version and installed version don't match, just
reinstall with:

```powershell
python -m pip install --upgrade --force-reinstall -e ".[dev]"
```

You can also install from a wheel if you'd rather:

```powershell
python -m build
python -m pip install --upgrade dist\snoop_osint-2.1.0-py3-none-any.whl
```

Installing never touches your saved cases. If you're working from a checkout
that already has a `data/dossiers` folder, it keeps using that. Set
`SNOOP_DATA_DIR` if you want cases saved somewhere else; a fresh install
defaults to `~/.snoop`.

## Starting an investigation

```text
snoop "Theo Lindqvist" --mode deep
snoop "Theo Lindqvist" --context "cybersecurity" --context "Canada"
snoop "whoamitang" --as username
snoop "Theo Lindqvist" --accounts-only
snoop talk --case last
snoop talk --case last --message "Search Google for this name and read relevant pages"
snoop search --case CASE_ID --engine google --query '"Theo Lindqvist"'
snoop web
```

Running `snoop TARGET` and clicking Investigate in the web app both trigger
the same full workflow. `--accounts-only` (or `--mode accounts`) is the
smaller, explicit option that just probes usernames. `snoop talk` picks up
your newest case by default, or you can be specific with `--case CASE_ID` or
`--case last`.

Here's the loop it runs on repeat:

```text
clean up the input, plan searches and account checks, run the best lead,
read what it finds, pull out evidence and new clues, update its guesses
about identity, re-rank what's left, and keep going until it stalls,
gets stopped, runs out of leads, or hits budget
```

Name searches cover quoted and unquoted versions, common order and accent
variants, combinations with context you give it, and targeted searches like
`site:`, `intitle:`, `inurl:`, and `filetype:pdf`. If it finds a new alias,
domain, document, or a `sameAs`/`rel=me` link, that becomes a follow up lead
on its own. Repeated queries, duplicate URLs, mirrors, repeated account
checks, and link loops all get filtered out so it doesn't waste time.

Every planned action shows you its type, its arguments, what clue it came
from, why it's worth doing, what it expects to find, its status, its score,
where it came from, and if it got skipped, why. Use `plan`, `leads`, `step`,
`run`, `pause`, `continue`, and `stop` to steer things. Everything finished
gets saved right away, so the remaining queue survives a cancel or even a
restart. And it always tells you coverage is limited, never that it saw
everything.

## Presets and budgets

| Preset | Searches | Page/document fetches | Account probes | Model calls | Pivot depth |
|---|---:|---:|---:|---:|---:|
| quick | 8 | 12 | 45 | 4 | 1 |
| standard | 18 | 30 | 110 | 10 | 2 |
| deep | 40 | 60 | 200 | 20 | 3 |

These are just ceilings, not goals to hit. If nothing useful is left to do,
or progress stalls out, it stops early instead of burning the rest of the
budget. Search capacity and account probing have their own separate pools so
one doesn't eat into the other. Set a default with
`SNOOP_WORKFLOW_PRESET=standard`, or pick one per run with
`--mode quick|standard|deep`.

## Setting up Google and Brave search

Google results come through SerpAPI, and SNOOP always labels them as
**Google via SerpAPI**, never just "Google." Brave is a completely separate
index and gets labeled **Brave Search**. SNOOP doesn't use Google's old
Custom Search JSON API for setup, since that one's closed to new signups and
is being shut down for everyone else on January 1, 2027.

1. Grab a SerpAPI key at <https://serpapi.com/search-api>, and/or a Brave
   Search key at <https://api-dashboard.search.brave.com/api-reference/web/search/get>.
2. Copy `.env.example` to `.env`.
3. Set one or both of these, no quotes needed around the values:

```dotenv
SERPAPI_KEY=your_serpapi_key
BRAVE_SEARCH_API_KEY=your_brave_key
SNOOP_SEARCH_ENGINE=google
SNOOP_SEARCH_FALLBACK=1
SNOOP_SEARCH_HL=en
SNOOP_SEARCH_GL=us
```

4. Check that it's working and try a real search:

```powershell
snoop providers
snoop search --case last --engine google --query '"Theo Lindqvist"'
```

Search APIs can cost money depending on your plan, so SNOOP will never
quietly turn on a paid provider for you. If it falls back to another
provider, it still labels that provider honestly. If you haven't set up
either key, a full case will just tell you web search isn't available, keep
your searches queued up for later, and keep going with whatever it can do
without search. You can also bring your own result links into the same case
without pretending SNOOP found them automatically:

```powershell
snoop manual-search --case last --query '"Theo Lindqvist"' `
  --url https://example.org/article --url https://example.org/profile `
  --query-link "https://www.google.com/search?q=%22Theo+Lindqvist%22" `
  --note "selected manually from a browser search"
```

Those get labeled `manual assistance` in the case. It still keeps the exact
query, provider, rank, title, URL, snippet, when it was fetched, and any
source date you gave it. And it reads the actual original page before
treating a snippet as real evidence.

## CLI and web commands, all shared

One command registry handles help text, arguments, what each command needs,
what it returns, its progress events, and how it cancels. That same setup
powers one shot CLI commands, `snoop talk`, the web buttons, and the web
command bar. In the web app or in talk, you can skip typing `snoop` and
`--case` since it already knows which case you're on.

| Family | Commands available in CLI, talk, and web composer |
|---|---|
| Investigate | `investigate "Name" [--mode full|accounts|quick|standard|deep] [-c FACT]` |
| Workflow | `plan`, `run`, `step`, `pause`, `continue`, `stop`, `context "fact"` |
| Cases | `cases`, `resume CASE|last`, `case` |
| Search | `search --query QUERY [--engine google|brave] [--count N]`, `manual-search` |
| Accounts | `accounts [REF]`, `aliases`, `anchor URL`, `deepen REF` |
| Sources | `read URL`, `follow REF [--depth 1|2]` |
| Discovery | `document URL`, `archive URL|DOMAIN`, `domain DOMAIN`, `image URL [--reverse]` |
| Frontier/imports | `leads [--status STATUS]`, `queries`, `sources [ID]`, `import ...` |
| Evidence | `evidence REF`, `compare REF1 REF2`, `verify REF` |
| Decisions | `pick A`, `merge A B`, `split A REF`, `keep REF`, `discard REF`, `undo` |
| Views | `graph`, `timeline [A]`, `diff CASE1 CASE2` |
| Output | `ask QUESTION`, `report`, `export [--redact]` |
| Diagnostics | `providers`, `doctor` |

Run `snoop help` any time to see everything it can do. You can put
`--case CASE_ID` anywhere in the command. Typos or extra arguments will
throw an error instead of just getting silently ignored. If you want
different output, try `--quiet`, `--plain`, or `--json`, and Rich also
respects `NO_COLOR`. When it's not running interactively, it skips the live
animations automatically.

A few examples you'd type inside `snoop talk` or the web command bar:

```text
plan
step
search --engine google --query '"Theo Lindqvist" cybersecurity'
read https://example.org/interview
aliases
graph
report
```

You can also just talk to it normally and it'll route your request to the
right command. Questions get answered from evidence it already has, and
something like "Search Google for this name" will actually run the search
tool as long as the provider is set up.

You can drop your own leads into an existing case too, and they'll stay
labeled as things you added rather than things SNOOP found on its own:

```text
import --url https://example.org/profile --domain example.org
import --document https://example.org/public-paper.pdf
import --authorized-email me@example.org --search-email
import --text "Public lead supplied by the analyst: @projectalias"
```

## How discovery works right now

| Method | What it does |
|---|---|
| Names and context | Tries name variants and context aware searches, plus targeted ones; corrections and aliases stay as guesses until backed up |
| Accounts and handles | Starts with handles it actually found in sources, then tries a bounded set of guessed handles across its connector catalog |
| Reading pages | Pulls the main text, canonical URL, authors, dates, JSON+LD person info, `sameAs`/`rel=me` links, other links, feeds, and does a bounded crawl of sitemaps and internal pages |
| Mentions and publications | Tells apart the author of a page from the subject it mentions; handles articles, events, interviews, projects, podcasts, videos, and transcripts normally |
| Documents | Fetches PDFs safely over HTTP(S), pulls text, metadata, and links, and records dates and locations when it can; install `.[pdf]` for that |
| OCR and images | Install `.[ocr]` for local OCR; `image URL --reverse` will explicitly send a public image URL to SerpAPI Google Lens |
| Following links | Follows profile, portfolio, and link in bio links, tracking where each one came from, with limits and loop detection |
| Public platform activity | Uses existing public profile and API lookups plus project and repo metadata; it never collects repo secrets |
| Archives | Checks the Wayback Machine and Common Crawl for known URLs or domains, within limits; it doesn't do free text person search there |
| Domains | Pulls public DNS, RDAP, and certificate transparency clues for domains in scope; shared hosting is never treated as proof of ownership |
| Imports | Anything you add yourself, URLs, anchors, context, or authorized identifiers, stays labeled as coming from you |

Slow or broken sources get cut off by `SNOOP_ACTION_TIMEOUT` (45 seconds by
default). Pulling text out of PDFs runs outside the main process and has its
own limit, `SNOOP_DOCUMENT_PARSE_TIMEOUT` (8 seconds by default), so one bad
document can't freeze everything up. If something times out, it stays
recorded so you can look at it or retry later.

Any URL SNOOP fetches has to be HTTP(S), has to resolve to a public address,
has to stay public even through redirects, and has to fit inside its
response and depth limits. Anything pointing at loopback addresses, private
networks, link local addresses, or metadata endpoints gets blocked. TLS
checks stay on. Credentials only get sent to the exact provider they belong
to, and they get stripped out if a request gets redirected somewhere else.

## Cases, evidence, and identity guesses

A saved case (schema v3) keeps the original input and its scope, any context
or authorized info you gave it, accounts, aliases, domains, pages,
documents, publications and image clues, the exact queries and provider
responses, sources including ones that didn't work, evidence records, its
guesses about identity and any competing ones, lead status, actions taken,
your decisions, budgets, timeline, graph, summaries, and whatever's still
left to do.

Everything in a case has a stable ID, accounts, sources, evidence, queries,
leads, and actions. Anything marked as supported points back to real
evidence with a source. Records are honest about what kind of thing they
are: something the person said about themselves, something a third party
said, something you told SNOOP, a search snippet, a metadata clue, or an AI
guess. Graph connections (`links_to`, `authored`, `mentioned_in`, and
`user_selected`) always show where they came from and never assume two
things showing up together means a real relationship.

`pick`, `merge`, `split`, `keep`, and `discard` are your calls, saved as
decisions, not new evidence SNOOP found. A strong contradiction can split
one guessed identity into two. Not having info just means it's still
uncertain, not that it's wrong. Opening the same case in the CLI or the web
app gives you the same state either way, and case files are saved safely so
a crash mid write can't corrupt them.

## The web app

```powershell
snoop web --host 127.0.0.1 --port 8000
```

Then open <http://127.0.0.1:8000>. It's a clean, near black interface with a
case picker, the active case's name up top, a big search box to start an
investigation, one command bar for everything else, a live feed of what's
happening, a place to inspect sources and evidence, Overview, Sources,
Graph, and Timeline views, your provider status, real counters, and controls
for the workflow. Cases you make in the CLI show up in the web app and the
other way around too. If a web job is running and you close the tab, you can
just reopen it and pick the stream back up.

Animations only happen because something real happened, a query, a result, a
source, a lead, or a piece of evidence. It works fine on narrow screens and
respects `prefers-reduced-motion`. Anything untrusted gets shown as plain
text, never as something that could run as code.

## Presenter mode and exporting

Use `--presenter`, add `?redact=1` in the web app, or set this up:

```dotenv
SNOOP_PRESENTER_MODE=true
SNOOP_REDACT_VALUES=real-handle,real@example.com,Real Name
```

`export --redact` gives you HTML and JSON with real values swapped for
consistent placeholders like `PERSONAL_1`. That same swap applies to
everything, CLI and web events, nested case data, URLs, and excerpts. API
keys never show up in any export, redacted or not.

## Try it offline first

There's a full end to end test that uses the real planner and tools, with
only the search and web requests swapped out for local fake data. The alias
it finds can't just be guessed by the username generator, it has to actually
be discovered:

```text
Jonas Feldmark
  finds an indexed interview about him
  which links to his portfolio
  which reveals the unusual alias "quillmap" and a project called Fieldnotes
  it searches again using that alias
  finds a verified public profile and a press PDF
  and ends up with a full evidence chain and case summary, all source backed
```

Run just that one:

```powershell
python -m pytest tests/test_v3.py::test_full_investigation_discovers_the_alias_chain -q
```

The rest of that test file covers things like a useful mention with no
account attached, namesakes and people with missing names, alias pivots,
duplicate filtering, provider fallback, missing API keys, CLI and web
staying in sync, pausing, stopping, restarting, resuming, making sure
everything has a real source, resisting prompt injection, blocking unsafe
URLs and redirects, and the archive, domain, PDF, and OCR features. None of
it ever touches a real person.

## Recording a walkthrough

If you're doing a small authorized demo, set up one search provider and use
your own name or someone who's opted in.

1. Run `snoop doctor`, then `snoop providers`, to show it's ready without
   showing any keys.
2. Start `snoop "Authorized Name" --mode standard -c "relevant context"` and
   let the real events fill up the feed.
3. Open `snoop web`, pick the same case, and walk through Overview, Sources,
   and the ranked plan. Click into one finding to show its source.
4. Run `step`, then use the command bar for something like
   `search --engine google --query '"new alias" project'` followed by
   `read URL`.
5. Show `aliases`, `evidence REF`, `graph`, and `timeline`, and explain what's
   still uncertain where the evidence isn't complete.
6. Hit Ctrl+C during a CLI run, or use Pause or Stop in the web app, then run
   `snoop talk --case last` and show that the finished work and remaining
   leads are all still there.
7. Wrap up with `report` and `export --redact`.

If you don't have an authorized live target or a search key handy, just
record the offline fixture instead and label it as synthetic. Never make it
sound like it covered more of the web than it actually did.

## Checking your work

```powershell
python -m ruff check snoop tests
python -m pytest -q -p no:cacheprovider
python -m snoop evaluate
python -m build
```

The automated provider tests all use fake data. A real live test only
happens if you have a working search key and an actual authorized target.
Check `PROGRESS.md` and `CHANGELOG.md` for what's been verified so far.

## Handy links

1. [SerpAPI Google Search](https://serpapi.com/search-api)
2. [Brave Search API](https://api-dashboard.search.brave.com/api-reference/web/search/get)
3. [Google Custom Search status](https://developers.google.com/custom-search/v1/overview)
4. [Schema.org Person](https://schema.org/Person)
5. [Sitemaps protocol](https://www.sitemaps.org/protocol.html)
6. [Wayback CDX](https://github.com/internetarchive/wayback/tree/master/wayback-cdx-server)
7. [Common Crawl URL index](https://index.commoncrawl.org/)
8. [SerpAPI Google Lens](https://serpapi.com/google-lens-api)
9. [ICANN RDAP](https://www.icann.org/rdap)
