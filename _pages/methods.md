---
layout: page
title: "Methods"
permalink: /methods/
---

The protocol (a draft until it is frozen before screening), the eligibility criteria, and the per-database search
strings live under [`protocol/`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/tree/main/protocol)
in the repository. The protocol will be registered on OSF Registries before screening (DOI to follow).

## Databases queried

{% for s in site.data.sources %}
- **{{ s.name }}** — {{ s.endpoint }} (last run: {{ s.last_run | default: "pending" }})
{% endfor %}

## Eligibility criteria

See [`protocol/PICO.md`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/blob/main/protocol/PICO.md).

## PRISMA 2020 checklist

The 27-item checklist, with per-item anchors into the repository, lives
at [`protocol/prisma_checklist.md`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/blob/main/protocol/prisma_checklist.md).
