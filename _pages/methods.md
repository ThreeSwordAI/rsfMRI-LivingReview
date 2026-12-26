---
layout: page
title: "Methods"
permalink: /methods/
---

The protocol (frozen before screening, tag `protocol-v1`), the eligibility criteria, and the per-database search
strings live under [`protocol/`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/tree/main/protocol)
in the repository. The protocol is registered on OSF Registries: [doi:10.17605/OSF.IO/KS46R](https://doi.org/10.17605/OSF.IO/KS46R)
(26 December 2026, after the panel's title/abstract screening; the protocol was frozen and tagged
before the first screening vote, see the amendment log).

## Databases queried

{% for s in site.data.sources %}
- **{{ s.name }}** — {{ s.endpoint }} (last run: {{ s.last_run | default: "pending" }})
{% endfor %}

## Eligibility criteria

See [`protocol/PICO.md`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/blob/main/protocol/PICO.md).

## PRISMA 2020 checklist

The 27-item checklist, with per-item anchors into the repository, lives
at [`protocol/prisma_checklist.md`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/blob/main/protocol/prisma_checklist.md).
