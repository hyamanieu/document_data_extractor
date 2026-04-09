# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a proof-of-concept application for extracting structured data from PDF documents or similar. They may target the logistics/supply chain domain. 
It outputs structured YAML/JSON data according to a specified schema. The user is given a default schema which may be modified.

## Repository Structure

```
.claude/agents/          # Custom Claude Code sub-agents
examples/
  input/                 # Sample B/L PDF documents (Maersk format)
  output/extracted_data.yaml  # Target output schema for B/L extraction
```

## Custom Agents

Two specialized sub-agents are defined in `.claude/agents/` and available within Claude Code:

- **holoviz-app-architect** — for building production Panel dashboards/apps (multi-page, deployment-ready, complex state)
- **holoviz-data-explorer** — for exploratory data analysis and quick single-file visualizations using hvPlot/HoloViews/Panel

Use only `holoviz-app-architect` when building something meant for end-users or deployment.

## Target Data Schema

The default extraction output schema (see `examples/output/extracted_data.yaml`) includes:

- `company_name`, `bl_number`, `shipper`
- `port_of_loading`, `port_of_discharge`, `place_of_acceptance`, `place_of_delivery`
- `shipped_on_board_date`, `vessel_name`, `voyage_number`, `mark`
- `container_numbers` (list)
- `lots`

## Technology Stack

The project uses Python with the HoloViz ecosystem:
- **Panel** — dashboards and interactive data apps
- **hvPlot** — high-level plotting API over pandas/xarray
- **HoloViews** — declarative, composable visualizations
- **Datashader** — rendering large datasets
- **GeoViews** — geographic data visualization
- **Param** — parameter/configuration management
