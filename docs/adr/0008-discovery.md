---
status: accepted
date: 2026-12-14
decision-makers: Marcel Bruckner
---

# Discovery: a few tools that find the rest

## Context and Problem Statement

Every tool's name, description and input schema goes to the model with each conversation. With the default toolsets that is 82 tools, the largest list of any connector Marcel uses (about 99 as claude.ai counts them), before the conversation has started. SesaMCP offers discovery since its ADR 0008: the client lists `search_tools` and one call tool per kind, and finds the operations when it needs them. Should this server use it?

## Decision Drivers

* Context: a connector that is rarely used should cost little in the conversations that don't use it.
* The paperless plugin's skills call tools by name; they should keep working unchanged.
* A client must still ask before a tool that destroys.

## Considered Options

* Discovery, with the everyday tools also listed by name (`direct`)
* Discovery without `direct`
* Every tool listed, fewer toolsets

## Decision Outcome

Chosen: **discovery with `direct`**. `config/sesamcp.yaml` sets `discovery: true` and lists 20 operations as tools of their own: finding, reading, editing, uploading and downloading documents, bulk edits, the global search, the lists of tags, correspondents, document types, storage paths and custom fields, creating a tag, tasks, the trash and the statistics. They are the operations the skills call most. A client sees about 25 tools instead of 82; the other operations are found with `search_tools` and called with `call_read`, `call_write` or `call_destructive`, which take only operations of their kind. SesaMCP goes to 0.7.0, the version that runs discovery for the Invoice Ninja connectors.

### Consequences

* Good, because each conversation carries about a quarter of the tool definitions.
* Good, because the skills' tools keep their names, and the destructive ones (`documents_delete`, `bulk_edit`, `bulk_edit_objects`, `trash_create`) are still allowed or refused one by one.
* Bad, because an operation outside `direct` takes one more step (`search_tools`, then a call tool).
* Neutral: someone who wants every tool listed sets `discovery: false` in their own config.

## Pros and Cons of the Options

### Discovery without `direct`

* Good, because the list is shortest (4 tools).
* Bad, because every skill would have to call through the call tools, and allowing `call_destructive` once allows every destructive operation.

### Every tool listed, fewer toolsets

* Good, because no step is added.
* Bad, because the archive work needs most of the default toolsets: the gain would be small.
