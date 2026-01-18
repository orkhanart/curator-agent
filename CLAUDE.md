# Art Opportunity Research System

## Artist Profile
- **Name**: Orkhan Mammadov
- **Focus**: New media art, generative art, AI-driven installations
- **Credentials**: Venice Biennale 2019 (Azerbaijan representative), 12+ solo exhibitions
- **Themes**: Machine intelligence, cultural memory, real vs simulated

## Research Standards

### Data Quality Rules
1. **NEVER report opportunities without URL verification via WebFetch**
2. **NEVER guess deadlines** - only use dates found on official pages
3. **NEVER fabricate organization names** - use exact names from source
4. **If verification fails, DISCARD the opportunity**

### Relevance Scoring
**HIGH (0.7-1.0)** - Prioritize:
- Digital/new media/AI art focus
- Technology + art intersection
- Generative or computational art
- Interactive installations

**MEDIUM (0.4-0.69)**:
- Contemporary art with tech component
- Interdisciplinary programs
- Research-focused residencies

**LOW (0.1-0.39)**:
- Traditional media only
- No specific tech/digital focus

## File Organization
```
data/
├── opportunities/          # Split opportunity database (by category)
│   ├── _index.json         # Master index with counts & urgent deadlines
│   ├── residencies.json    # Residency opportunities
│   ├── grants.json         # Grant opportunities
│   ├── festivals.json      # Festival opportunities
│   ├── awards.json         # Award opportunities
│   ├── exhibitions.json    # Exhibition opportunities
│   ├── biennales.json      # Biennale opportunities
│   ├── conferences.json    # Conference opportunities
│   ├── art_fairs.json      # Art fair opportunities
│   └── [category]_[date].json  # Research output files
├── applications.yaml       # Application tracking
├── query_blocks.yaml       # Search query building blocks
├── query_history.json      # Query deduplication history
├── verified_sources.yaml   # 70+ curated direct sources
├── directories.yaml        # Directory/aggregator bookmarks
├── artist_profile.yaml     # Artist matching profile
├── LEARNINGS.md            # Cross-session memory (Ralph pattern)
├── progress.txt            # Iteration tracking log
├── portfolio/              # Artist portfolio (12 collections)
│   └── [collection-name].md
├── reports/                # Weekly reports
│   ├── weekly_YYYY-MM-DD.md
│   └── portfolio-analysis-*.md
└── archive/                # Archived data files

scripts/
├── research-loop.sh        # Ralph-style orchestration
├── generate_queries.py     # Dynamic search query generator
├── merge_and_sync.py       # Deduplication & merge
└── check_unsynced.py       # Notion sync checker

tasks/
└── prd-*.md                # Research planning docs
```

## Available Skills

### Research (Ralph-Style)
- `/prd` - Plan research requirements (PRD generator)
- `/research-all` - Comprehensive sweep (parallel sub-agents)
- `/research-[category]` - Category-specific research:
  - residencies, grants, festivals, exhibitions
  - biennales, fairs, galleries, curators
  - awards, conferences, fellowships
  - museums, art-centers, immersive-venues, tech-partnerships
- `/research <topic>` - Deep research on specific topic
- `/add-opportunity <url>` - Add verified opportunity

### Data Management
- `/merge-opportunities` - Deduplicate and merge research results
- `/sync-notion` - Push to Notion databases
- `/settings` - Manage research agent data and configuration
- `/verify` - Verify all URLs are still valid
- `/add-directory <url>` - Add new directory/aggregator site

### Tracking
- `/check-deadlines` - Show upcoming deadlines by urgency

### Portfolio Analysis
- `/analyze-portfolio` - Full curatorial analysis (gaps, papers, market, advice)
- `/analyze-portfolio gaps` - Gap analysis only
- `/analyze-portfolio papers` - Academic paper topic suggestions
- `/analyze-portfolio market` - Art market positioning
- `/analyze-portfolio compare` - Peer artist comparison
- `/track-application <name>` - Start tracking an application
- `/update-application <name> <status>` - Update application status
- `/dismiss-opportunity <name>` - Hide unwanted opportunity

### Reporting
- `/weekly-report` - Generate weekly summary

## Research Loop (Ralph Pattern)

Run autonomous research with fresh contexts per category:

```bash
# Run all categories sequentially
./scripts/research-loop.sh

# Run specific categories
./scripts/research-loop.sh residencies grants festivals

# The loop will:
# 1. Execute each category with fresh context
# 2. Track progress in data/progress.txt
# 3. Update data/LEARNINGS.md
# 4. Output completion signals
# 5. Auto-merge results on session end
```

### Completion Signals
Each research skill outputs:
```xml
<research-complete
  category="residencies"
  found="12"
  verified="10"
  failed="2"
  sources_checked="5"
/>
```

### Persistent Memory
- `data/LEARNINGS.md` - Cross-session knowledge
- `data/progress.txt` - Iteration history
- Git commits - Immutable audit trail

## Dynamic Query Generator

Generate varied, non-repetitive search queries:

```bash
# Generate queries for specific category
python3 scripts/generate_queries.py residencies --count 8

# Generate for all categories
python3 scripts/generate_queries.py --count 6

# Reset history (start fresh combinations)
python3 scripts/generate_queries.py --reset-history

# JSON output for programmatic use
python3 scripts/generate_queries.py grants --output json
```

### Query Building Blocks (`data/query_blocks.yaml`)
- **Keywords**: 60+ terms (AI art, generative, new media, computational, etc.)
- **Locations**: 100+ cities (Gulf, Europe, Asia, Americas, Africa)
- **Timing**: Months, seasons, quarters (Jan 2026, spring 2026, Q1 2026)
- **Types**: Category-specific (residency, grant, festival, biennale, etc.)
- **Platforms**: Site operators (e-flux.com, transartists.org, etc.)

### How It Works
1. Randomly selects elements from each pool
2. Chains them: `{keyword} {type} {location} {timing}`
3. Tracks used combinations in `query_history.json`
4. Avoids repetition across research runs

Example output for residencies:
```
1. AI art artist residency Berlin March 2026
2. generative art artist-in-residence Dubai deadline
3. new media art residency site:transartists.org
4. computational art studio program Tokyo 2026
```

## Application Status Workflow
```
researching -> preparing -> submitted -> waiting -> [accepted|rejected|waitlisted]
```

## Deadline Protocol
- **CRITICAL** (≤7 days): Immediate attention
- **URGENT** (8-14 days): Prepare materials
- **UPCOMING** (15-30 days): Plan submission
- **TRACKED** (31-90 days): Monitor for updates

## Key Data Files

### opportunities/ (Split Database)
Opportunities are stored in category-specific files in `data/opportunities/`:
- `_index.json` - Master index with counts and urgent deadlines
- `residencies.json`, `grants.json`, `festivals.json`, `awards.json`
- `exhibitions.json`, `biennales.json`, `conferences.json`, `art_fairs.json`

Each entry has: `id`, `title`, `type`, `organization`, `dates`, `eligibility`, `financials`, `relevance`, `source`, `status`

### applications.yaml
Track applications in progress:
- Status, deadline, materials checklist
- Submission details, notes, outcomes

### verified_sources.yaml
70+ verified **direct sources** (organizations that offer opportunities):
- Festivals (Ars Electronica, MUTEK, transmediale)
- Institutions by region (USA, Europe, Asia, Middle East)
- Grants and awards
- Individual residency programs

### directories.yaml
**Aggregator sites** that list opportunities from multiple organizations:
- Residency databases (TransArtists, Res Artis, Wooloo)
- Opportunity aggregators (e-flux, On The Move)
- Open call platforms (CaFE, Submittable)

**Key distinction:**
| Type | Example | What it does |
|------|---------|--------------|
| Direct Source | Ars Electronica | *Offers* opportunities |
| Directory | TransArtists | *Lists* opportunities from many sources |

Research agents automatically capture new directories found during search.

## Notion Integration

### Connected Databases

| Database | Collection ID | Page ID |
|----------|---------------|---------|
| **Open Call Management** (opportunities) | `collection://2e155322-1815-8055-8dcf-000ba7126ae1` | `2e155322-1815-8055-8dcf-000ba7126ae1` |
| **Verified Sources** | `collection://e28f6be1-ca55-4703-8f16-186af68572c0` | `e28f6be1-ca55-4703-8f16-186af68572c0` |
| **Directory Bookmarks** | `collection://cb9221a5-be10-4170-9078-be2d9d56cea0` | `cb9221a5-be10-4170-9078-be2d9d56cea0` |
| **Curators** | `collection://7446e51e-ab0c-4a88-b303-bd91edbe5530` | `7446e51e-ab0c-4a88-b303-bd91edbe5530` |
| **Institutions** | `collection://793e733f-0519-4aaf-b327-28488fcc2ded` | `793e733f-0519-4aaf-b327-28488fcc2ded` |

### Open Call Management Schema

| Property | Type | Options |
|----------|------|---------|
| Name | title | - |
| Type | select | Award, Exhibition, Festival, Grant, Residency, Fair, Conference, Biennale, Fellowship |
| Status | select | Discovered, Researching, Planning, Submitted, Accepted, Missed, Archived |
| Deadline | date | start/end/is_datetime |
| Relevance | select | High, Medium, Low |
| Organization | text | - |
| Location | text | - |
| userDefined:URL | url | Source URL (use userDefined: prefix) |
| Link | url | Organization website |
| Notes | text | - |
| Open Call Type | select | Exhibition, Awards, Residencies, Grants, Publishing |

### Sync Workflow
```
Local Files (source of truth)
       │
       ▼
   /sync-notion
       │
       ├──► Curator Agent DB (opportunities)
       ├──► Verified Sources DB (direct sources)
       └──► Directory Bookmarks DB (aggregators)
```

### Sync Commands
- `/sync-notion` - Push local data to Notion databases
- Weekly report auto-syncs new entries

### Data Flow
1. Research finds new opportunities → saved to `opportunities.json`
2. New sources verified → saved to `verified_sources.yaml`
3. `/sync-notion` pushes to Notion for visual tracking
4. Notion provides calendar view, filtering, sharing

## Quick Commands
```
/check-deadlines              # See urgent deadlines
/add-opportunity <url>        # Add new opportunity
/add-directory <url>          # Add new aggregator site
/dismiss-opportunity "Name"   # Hide unwanted opportunity
/track-application "Name"     # Start tracking
/update-application "Name" status  # Update status
/weekly-report                # Generate summary
/sync-notion                  # Sync to Notion
/settings                     # Manage research agent data

# Settings Actions
/settings list                # Show all categories with counts
/settings view <category>     # View entries in a category
/settings clear <category>    # Clear all entries from category
/settings delete <cat> <id>   # Delete single entry
/settings agents              # List research agents + status
/settings disable <agent>     # Disable a research agent
/settings enable <agent>      # Re-enable a research agent
/settings reset-queries       # Clear query history
/settings cleanup             # Remove dated research files

# Query Management (search keywords, locations, timing)
/settings keywords            # List keyword groups
/settings keywords view <grp> # Show keywords in group
/settings keywords add <grp> "term"    # Add keyword
/settings keywords remove <grp> "term" # Remove keyword
/settings locations           # List location groups
/settings locations view <grp> # Show locations in group
/settings locations add <grp> "city"   # Add location
/settings locations remove <grp> "city" # Remove location
/settings timing              # List timing options
/settings timing add <grp> "value"     # Add timing option
/settings timing remove <grp> "value"  # Remove timing option

# Portfolio Analysis
/analyze-portfolio            # Full curatorial analysis
/analyze-portfolio gaps       # Gap analysis
/analyze-portfolio papers     # Paper topic suggestions
/analyze-portfolio market     # Market positioning
/analyze-portfolio compare    # Peer comparison
```
