---
layout: page
title: "rs-fMRI and deep learning: a living review"
---

{% assign counts = site.data.prisma_counts %}
<p class="home-lead">A living systematic review (PRISMA 2020) of deep learning and foundation models for
prediction from resting-state fMRI, including the reliability of their attributions and how studies
handle the non-neural parts of the BOLD signal.{% if counts %} <strong>{{ counts.included_studies }}</strong>
included studies, snapshot {{ counts.snapshot_date }}.{% else %} Protocol registered on OSF (<a href="https://doi.org/10.17605/OSF.IO/KS46R">doi:10.17605/OSF.IO/KS46R</a>); screening in progress.{% endif %}</p>

{% if counts %}{% include taxonomy.html %}{% endif %}

## About this review

Every number on this site comes from the same corpus the manuscript cites and is regenerated with
each update.

- [**Corpus**]({{ "/corpus/" | relative_url }}): all included studies with their extracted data.
- [**PRISMA flow**]({{ "/prisma/" | relative_url }}): identification, screening and inclusion counts.
- [**Methods**]({{ "/methods/" | relative_url }}): the frozen protocol, its amendments and the search strings.
- [**Human check**]({{ "/check/" | relative_url }}): the author's validation and adjudication queue.
- [**Contribute**]({{ "/contribute/" | relative_url }}): add a paper through a reviewed GitHub pull request.
- [**Change log**]({{ "/changelog/" | relative_url }}): what changed in each update.

## How to cite

See [`CITATION.cff`](https://github.com/ThreeSwordAI/rsfMRI-LivingReview/blob/main/CITATION.cff).
