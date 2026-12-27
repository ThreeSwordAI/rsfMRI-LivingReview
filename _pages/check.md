---
layout: page
title: "Human check"
permalink: /check/
---

These are the items the protocol (§6 *Validation*, §7) leaves to the author. Each queue opens
one item at a time. Your labels are saved in this browser only. **Export** downloads them as a
JSON file, and `amlr human-import <file>` writes them into the review.

- **Title/abstract sample:** 200 records drawn at random from the screened records. The panel's
  votes and decision stay hidden until you decide, so this first answer is blind and measures the
  panel's sensitivity and specificity (the protocol's primary analysis). If you show the votes
  with <kbd>V</kbd> before deciding, that record no longer counts as blind.
- **Full-text splits:** all reports where one of the three models disagreed. Your decision
  replaces the panel decision. Panel includes are listed first.
- **Extraction conflicts:** fields where all three extractors gave different answers. Pick one of
  their answers or enter your own.
- **Seed papers:** the 15 known eligible papers of the seed set; the panel included all of them
  at calibration.

**Second rater:** open this page as `/check/?rater=<your-name>` (letters, digits or hyphens). It
shows only your 50 records, a fixed random part of the title/abstract sample, and never the
panel's votes or the author's labels. Export when you are done and send the file to the author;
`amlr human-import` keeps it apart from the author's labels and reports the human–human
Cohen's κ (protocol §6).

Keys: <kbd>I</kbd> include · <kbd>1</kbd>–<kbd>5</kbd> exclude with E1–E5 · <kbd>U</kbd> unsure ·
<kbd>←</kbd>/<kbd>→</kbd> previous/next · <kbd>N</kbd> next open item · <kbd>V</kbd> show the
panel votes.

<link rel="stylesheet" href="{{ '/assets/css/check.css' | relative_url }}">
<div id="hc" data-queue="{{ '/assets/human_check.json' | relative_url }}"><p class="hc-loading">Loading the queue…</p></div>
<script src="{{ '/assets/js/check.js' | relative_url }}"></script>
