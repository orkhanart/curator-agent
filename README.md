# Curator Agent

An AI-powered research system for discovering and tracking art opportunities. Built with Claude Code custom skills for autonomous research across residencies, grants, festivals, exhibitions, and more.

## Features

- **Autonomous Research**: Ralph-style orchestration for multi-session research loops
- **Verified Sources**: 70+ curated direct sources (festivals, institutions, grants)
- **Smart Query Generation**: Dynamic, non-repetitive search queries
- **Deadline Tracking**: Urgency-based alerts (critical, urgent, upcoming)
- **Notion Integration**: Sync opportunities to Notion databases
- **Portfolio Analysis**: Gap analysis, market positioning, peer comparison

## Architecture

```
curator_agent/          # Main Python application
├── core/               # Core models and database
├── research/           # Research agents and scrapers
├── sync/               # Notion sync modules
├── scheduler/          # Background task scheduling
├── ui/                 # Textual TUI interface
└── utils/              # Utility functions

scripts/                # Automation scripts
├── research-loop.sh    # Ralph-style orchestration
├── generate_queries.py # Dynamic query generator
├── merge_and_sync.py   # Deduplication and merge
└── check_unsynced.py   # Notion sync checker

ralph/                  # Ralph orchestration system
└── ralph.sh            # Main orchestrator

data/                   # Data storage (gitignored)
├── opportunities/      # Opportunity database (by category)
├── applications.yaml   # Application tracking
├── verified_sources.yaml
├── directories.yaml
└── query_blocks.yaml   # Search query building blocks
```

## Quick Start

### Prerequisites

- Python 3.11+
- Claude Code CLI with custom skills
- Notion API token (for sync features)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/curator-agent.git
cd curator-agent

# Install dependencies
pip install -r curator_agent/requirements.txt

# Create data directory structure
mkdir -p data/{opportunities,applications,portfolio,reports,cache}

# Copy example configs (customize as needed)
cp examples/artist_profile.example.yaml data/artist_profile.yaml
cp examples/verified_sources.example.yaml data/verified_sources.yaml
```

### Configuration

1. Create `data/artist_profile.yaml` with your artist profile
2. Configure `data/query_blocks.yaml` with search keywords and locations
3. Set up Notion integration in environment variables

### Usage

```bash
# Research specific categories
/research-residencies
/research-grants
/research-festivals

# Run comprehensive research (all categories)
/research-all

# Check deadlines
/check-deadlines

# Sync to Notion
/sync-notion
```

## Available Skills

### Research
- `/research-all` - Comprehensive sweep across all categories
- `/research-[category]` - Category-specific research:
  - residencies, grants, festivals, exhibitions
  - biennales, fairs, galleries, curators
  - awards, conferences, fellowships
  - museums, art-centers, immersive-venues, tech-partnerships
- `/research <topic>` - Deep research on specific topic

### Data Management
- `/add-opportunity <url>` - Add verified opportunity
- `/add-directory <url>` - Add aggregator site
- `/merge-opportunities` - Deduplicate and merge
- `/sync-notion` - Push to Notion databases
- `/verify` - Verify all URLs

### Tracking
- `/check-deadlines` - Show upcoming deadlines
- `/track-application <name>` - Start tracking
- `/update-application <name> <status>` - Update status
- `/dismiss-opportunity <name>` - Hide opportunity

### Analysis
- `/analyze-portfolio` - Full curatorial analysis
- `/weekly-report` - Generate weekly summary

## Research Loop (Ralph Pattern)

Run autonomous research with fresh contexts per category:

```bash
# Run all categories sequentially
./scripts/research-loop.sh

# Run specific categories
./scripts/research-loop.sh residencies grants festivals
```

Each research session outputs completion signals and updates persistent memory in `data/LEARNINGS.md`.

## Data Quality Rules

1. **NEVER report opportunities without URL verification**
2. **NEVER guess deadlines** - only use dates from official pages
3. **NEVER fabricate organization names** - use exact names from source
4. **If verification fails, DISCARD the opportunity**

## Relevance Scoring

| Score | Focus |
|-------|-------|
| HIGH (0.7-1.0) | Digital/new media/AI art, technology + art intersection |
| MEDIUM (0.4-0.69) | Contemporary art with tech component, interdisciplinary |
| LOW (0.1-0.39) | Traditional media only, no tech focus |

## License

MIT

## Contributing

Contributions welcome! Please read the contribution guidelines first.
