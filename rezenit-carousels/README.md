# RezenIt daily carousels

15 carousels per day (5 each for Shalini, Tanmay and Yash), 6 slides each, (1080×1350, 4:5) about quitting p*rn, ending in a RezenIt app CTA.

```
assets/            app.jpg (app screenshot), logo-t.png / mark-t.png (transparent logo)
content/           <YYYY-MM-DD>.json (slide copy) + <YYYY-MM-DD>-captions.md
carousels/         rendered output: "<Person>/<DD-MM-YY> Carousel <n>/<1..6>.png" + manifest.json
                   (Person = Shalini, Tanmay, Yash; days before 06-11 sit at the top level)
render.js          content JSON -> PNG slides (Playwright)
```

## Brand facts (from rezenit.com — use these, don't invent features)
- Positioning: "Break the loop. Build a life that does not need the escape." For people tired of white-knuckling it alone.
  Shame-free, private by design, science-informed tools, real support when urges hit.
- Features: 1-on-1 accountability (matched with real people), p*rn blocker, streak tracking, step-by-step recovery
  program (guided audio sessions + daily actions), anonymous community, public habit tracking (partner sees progress),
  panic button (instant tools to stop urges), AI therapist & coach, daily journaling, "Learn the truth" guides.
- Stores: App Store and Google Play. Site CTA: "One download. A steadier week starts tomorrow."
- RezenIt is a self-help tool, not a substitute for professional care: never make medical promises.
- CTA slides: set `features` to 3 short chips matching the carousel's topic.

## Backgrounds per person (each posts from a different account — keep them distinct)
- **Shalini:** the brand navy/purple/plum darks, varied per carousel (e.g. #0C1633, #1A1036, #0B1A3A, #22102E, #0A1A30). No green or teal.
- **Tanmay:** black, `#050508`, on all 5 carousels. Accents can vary.
- **Yash:** deep emerald green, `#04241A`, on all 5 carousels. Accents: mint/cyan `a1` with blue or lavender `a2`.

## NUMBER-LED FORMAT — the main format (user feedback 19-11-26, overrides everything below it)
The Reddit-thread style (16–19 Nov) did not perform and is retired — don't use composite stories, debate posts or
"what you're really looking for" essays as the default. Go back to the 10-11 style, and make EVERY carousel number-led:
- **Slide 1 starts with a number + a list word**, then frames the problem: "5 things…", "7 ways…", "6 facts…",
  "9 signs…", "4 mistakes…", "8 habits…", "3 reasons…", "10 lies…", "6 questions…", "5 rules…", "7 truths…",
  "4 stages…", "5 myths…", "6 triggers…". Vary the number and the list word across the 15.
- **Structure:** slide 1 = number hook naming the p*rn problem · slides 2–4 = the numbered points that explain
  (interpret) the problem · slide 5 = the solution / what to do (plus save/share or comment note) · slide 6 = CTA.
  For "facts"/"signs" lists the points are the problem and slide 5 gives the fix; for "ways"/"rules" lists slides
  2–4 can be the steps and slide 5 the "do this tonight" summary.
- Keep everything else from the content strategy: No Nut November framing (2+ per person through Nov 30), a real
  number from the stats bank per person, harsh/direct tone 1–2 per person, no promotion on slides 1–5, p*rn named.
- render.js warns "hook doesn't start with a number" — fix it.

## Content strategy (user feedback, 10-11-26) — follow on every run
**What performed best so far:** "7 signs p*rn is quietly running your life" (239 views, 2 saves) and
"What happens when you quit p*rn for 90 days" (202 views). Checklists/"signs" listicles and timelines win.
Make more in those formats, and better: "9 signs…", "Day 1 → Day 30 of No Nut November", "What p*rn does to
you in 1 week / 1 month / 1 year", "Signs your brain is healing", "The 5 stages of quitting p*rn".

1. **No Nut November (all of November):** at least 2 of each person's 5 carousels (6+ of 15) are framed around
   NNN — the day number ("Day 11 of NNN"), the mid-month wall, "you failed NNN, now what", "after NNN ends".
2. **Proven formats:** at least 2 per person are a signs/checklist listicle or a timeline.
3. **Not promotional:** slides 1–5 are 100% help for the community. No app, no features, no "RezenIt", no
   "panic button / in your app". Generic advice ("block p*rn", "tell a friend") is fine. The template already
   removes branding from slides 1–5. Slide 6 is 100% promotional (logo, name, app image, features, download).
4. **Real numbers:** at least 1 carousel per person uses a number from the stats bank below, with its source named
   on the slide. Never invent a stat; if you find a new one, add it to the bank with its source first.
5. **Bold and direct — very harsh is allowed:** drill-sergeant tone, call out excuses, lies and wasted time
   ("Stop lying to yourself." "You're not tired. You're avoiding your life."). Aim the harshness at the habit and the
   excuses, never at the person's worth — no "you're worthless/disgusting", nothing about self-harm. Mix 1–2 harsh
   carousels per person with supportive ones.
6. **Built to be saved and shared:** write things people want to keep (checklists, timelines, scripts, numbers)
   and send to a friend. The template adds "Save this" on slide 1, "Save for later" on 2–4 and "Send this to someone
   who's struggling" on slide 5; slide 5's note can also ask for a save/share instead of a comment.
7. CTA (slide 6) title must fit on 2 lines; render.js warns on overflow.

## Stats bank (verified — cite the source on the slide, keep the wording hedged)
- ~13% of web searches were for erotic content — analysis of ~400 million searches (Ogas & Gaddam, "A Billion Wicked Thoughts", 2011).
- P*rnhub alone had 42 billion visits in 2019 — about 115 million a day; average visit 10 min 28 sec (P*rnhub 2019 Year in Review).
- P*rnhub recorded 39 billion searches in 2019 (P*rnhub 2019 Year in Review).
- 54% of U.S. teens had seen p*rn by age 13; 15% at 10 or younger (Common Sense Media, 2023, ~1,300 teens).
- Earlier first exposure is linked to more frequent use and higher risk of compulsive use (University of Glasgow systematic review, 2025).
- 10.3% of men and 7.0% of women reported clinically relevant distress from trouble controlling sexual urges/behaviour; 8.6% of adults screened positive (Dickenson et al., JAMA Network Open, 2018, 2,325 U.S. adults).
- 3.2% of 82,243 people across 42 countries were at risk of problematic p*rn use on a conservative measure (up to 16.6% on others); men highest (Bőthe et al., Addiction, 2024, International Sex Survey).
- Only 4–10% of people with problematic p*rn use had ever sought treatment (same study).
- A 2025 study of 2,000+ men linked binge sessions, tab-jumping and tolerance to losing control over p*rn use (Addictive Behaviors, 2025).
- WHO's ICD-11 includes compulsive sexual behaviour disorder (since 2019).
- 56.7% of 1,008 young adults (Rhode Island) had viewed p*rn and 7.9% (~1 in 13) screened positive for p*rn addiction; insomnia was linked to higher odds, mainly in heterosexual men (2024 survey data, published 2025).
- Each extra hour of screen time after going to bed was tied to 59% higher odds of insomnia symptoms (Frontiers in Psychiatry, 2025, ~40,000 Norwegian students). Screens in general, not p*rn specifically — say so.
- Arithmetic is fine: 30 min/day = ~182 hours/year.
- 46% of men aged 18–39 intentionally viewed p*rn in a given week (Journal of Sex Research, nationally representative samples, 2014 data).
- 42% of men aged 18–29 watch p*rn daily or several times a week; another 26% weekly or less (Institute for Family Studies / YouGov, 2026, 2,000 young men — advocacy-linked, say so if asked).
- 21–37% of people with problematic p*rn use wanted treatment but didn't get it, e.g. because of cost (Bőthe et al., Addiction, 2024).
- 26% (about 1 in 4) of men seeking help for new erectile dysfunction at one clinic were 40 or younger (Capogrosso et al., Journal of Sexual Medicine, 2013, 439 patients). One clinic, not population prevalence; doesn't prove p*rn causes ED — always say "see a doctor".
- In 1,755 couples, bigger differences in partners' p*rn use were linked to lower relationship satisfaction and stability, less positive communication and more conflict (Willoughby et al., 2016).
- Secret ("unknown to partner") p*rn use was linked to the user reporting lower relationship satisfaction and intimacy that day (Vaillancourt-Morel et al., 2023, daily-diary study). Short-term effect — say so.
- 36% of daily p*rn users said they feel lonely all or most of the time, vs 20% of those who rarely or never watch (Institute for Family Studies / YouGov, Sept 2024). Correlational — loneliness and p*rn may feed each other.
- 61% of U.S. adults said they view p*rn, up from 55% in 2015; half of users say "no one" knows about their use; 84% say no one helps them avoid it; 39% of Gen Z adults view it daily or weekly (Barna / Pure Desire, "Beyond the P*rn Phenomenon", 2,976 U.S. adults surveyed Oct 2023, published 2024; faith-based publisher — fine to cite, name the source).
- About 21% of 3,419 men aged 18–35 who'd tried sex in the past 4 weeks reported some degree of erectile dysfunction; how often they watched p*rn was NOT linked to ED, but problematic (out-of-control) use was (JMIR Public Health and Surveillance, Belgian survey, 2021/22).
- A 2025 meta-analysis of 21 studies (138,192 adults, North America/Europe/Asia): men who used p*rn reported worse sexual function and lower satisfaction than women who used it. Can't prove cause — say so.
- About 14% of 1,298 men said they were interested in treatment for their p*rn use, but only 6.4% had ever sought it; more past quit attempts went with more interest in treatment (Kraus et al., 2016, "Clinical characteristics of men interested in seeking treatment for use of pornography").
- 64% of young men (and 13% of young women) aged 20 used online p*rn; male users reported lower life satisfaction, more depressive symptoms and a poorer self-image, even accounting for earlier wellbeing (ESRI, Growing Up in Ireland, ~4,500 20-year-olds, March 2024). Correlational.
- In a randomized study of 176 regular p*rn users (undergraduates), a 7-day abstinence group did not report more craving or withdrawal-type symptoms than controls; possible effects only in very heavy, problematic users (Fernandez et al., Archives of Sexual Behavior, 2023). Use it to defuse "withdrawal" fear — note the student sample.
- P*rnhub reached 18% of UK adults in May 2023, the most-used p*rn service there (Ofcom, Online Nation 2023).
- 23.3% of 614 Egyptian medical students had problematic p*rn use; they reported fewer study hours, lower test scores and more depression, anxiety and stress (International Journal of Psychiatry in Medicine, 2025). Correlational.
- About 10% of U.S. adults under 40 watch p*rn at least daily; men are about twice as likely as women to be daily users (Institute for Family Studies / YouGov, 2,000 adults 18–39, Sept 2024).
- 54% of Britons say p*rn's impact on real-life relationships between men and women is a problem, rising to 62% of men aged 18–34 (Ipsos UK for JOE, fieldwork 13–18 Feb 2026, 2,485 adults aged 16–75).
- A 2025 meta-analysis of problematic p*rn use prevalence found about 4.0% of Australian men vs 1.0% of women, with big differences by region, sample and screening tool (Chew et al., Sexual Health, 2025).
- Almost 1 in 3 dating women worry their partner is more attracted to p*rn than to them, and about the same share worry he isn't truthful about his use (Wheatley Institute / BYU, National Couples and P*rnography Survey, 2021).
- 54% of young men worry they watch too much p*rn and 49% worry they struggle to quit or cut back (LADbible survey of 5,300+ 18–28-year-olds, Oct 2025 — media poll, name it as such).
- In a nationally representative sample of 2,075 U.S. adults, about 11% of men and 3% of women at least somewhat agreed they were addicted to p*rn; how often they watched, being male and moral incongruence (values clashing with use) predicted it (Grubbs, Kraus & Perry, Journal of Behavioral Addictions, 2019).
- A meta-analysis of 111 samples (121,728 people, studies 2012–2025) linked problematic p*rn use most strongly to craving and sexual shame (r≈0.54, few studies), then depression (0.32), emotion dysregulation (0.29), moral disapproval (0.27) and loneliness (0.23) (Sheikhi, Mohammadkhani & Akbari, Addictive Behaviors Reports, 2026). Mostly cross-sectional — linked, not causal.
- 63% of daily p*rn watchers said they feel like a failure, far more than young men overall (Institute for Family Studies / YouGov, 2,000 U.S. men aged 18–29, April 2026). Correlational; advocacy-linked source.
- Young men's support for making online p*rn harder to access rose from 43% (2021) to nearly two-thirds (2025) (Survey Center on American Life / AEI, 2025).
- About 20% (1 in 5) of couples said p*rn had been a source of conflict; 37% of men reported more p*rn use than their partner believed, and about a quarter said they actively hid it (National Couples and P*rnography Survey, Wheatley Institute / Austin Institute, 2021, 3,750 people in committed relationships + 713 couples).
- 72.2% of Polish university students who had tried to stop using p*rn recalled at least one withdrawal-like symptom (Dwulit & Rzymski, IJERPH, 2019). Self-reported recall — contrast with the Fernandez 2023 7-day RCT; say "many people describe".
- In 265 men in German-speaking Europe, problematic p*rn use looked like it may help some men mask depressive symptoms, like other "externalizing" behaviours (Walther, Ehlert & Komlenac, Journal of Behavioral Addictions, Sept 2025). Small, not representative — "a clue, not a diagnosis".
- In 890 Hungarian adults, frequent p*rn use and problematic p*rn use showed distinct psychological/motivational profiles rather than points on one severity scale ("Motivational pathways diverge between frequent and problematic pornography use", accepted Dec 2025).
- Fernandez 2023 extra detail: a little under half of the 7-day abstinence group viewed sexual content more than once despite instructions.
- 68% of ~15,000 people taking Recovery.com's online p*rn addiction self-assessment said they'd tried to cut down or stop and couldn't (self-selected sample — say so).
- Only 9% of U.S. adults said they had tried to stop using p*rn but couldn't (Barna Group research on p*rn; general-population sample).
- Young U.S. men were about 3× as likely as others to pay for creator p*rn such as subscription sites (16% vs 5%) and to view AI-generated p*rn (22% vs 7%) (Ipsos Consumer Tracker, "What's going on with young American men").
- In a 2-year study of 2,806 census-matched U.S. adults (5 waves, 2022–24), more frequent p*rn use went with more depressive symptoms; the authors say it doesn't prove cause. Moral disapproval predicted less use, not depression (Engelhardt et al., 2026, Psychiatry Research).
- Way et al. 2026 (Computers in Human Behavior, 1,316 adults): ~67% were "Early Engagers", the group with the highest distress. It concerns age of first exposure, so don't use it on slides (no-minors rule).
- About 81% of men and 36.6% of women aged 16–59 in Britain said they'd watched p*rn in the past year — the first time the survey asked (Natsal-4, The Lancet, Nov 2026, ~6,700 people, data 2022–24). On slides say "men"/"women" in Britain's national survey; don't quote the 16–24 breakdown (includes under-18s).
- 26% of surveyed Australian adults reported some experience with AI-generated p*rn; younger adults and men were more likely to have used it; relationship satisfaction didn't predict it (La Trobe University researchers, Archives of Sexual Behavior, Dec 2026; online convenience sample — say so).
- In 8,705 Hungarian adults (18–89, mean age 23; online survey, 2018 data), 4.8% met symptom criteria for problematic p*rn use but only 3.1% called themselves addicted; 63.7% of those meeting the criteria didn't see themselves as addicted (Széll et al., Frontiers in Psychiatry, Sept 2026). Self-report, cross-sectional; not a formal diagnosis.
- In 309 cohabiting couples (618 adults, Canada/U.S., followed 1 year), how often someone watched p*rn did NOT predict worse sexual well-being a year later; problematic use in women/gender-diverse partners went with lower partner sexual function; after correcting for multiple comparisons no overall links held (Bőthe, Vaillancourt-Morel et al., Archives of Sexual Behavior, 2026). Observational; mostly satisfied, well-educated sample — use as "control matters more than counts", never as "p*rn is fine".
- A meta-analysis of 51 studies (45,808 people, 2005–2024) found sexual compulsivity and impulsivity were the strongest correlates of problematic p*rn use; neuroticism and anxious attachment were also linked; conscientiousness and self-control went with less use (Akbari et al., Communication Research, 2026). Correlational; no effect sizes in the press summary — don't quote numbers beyond 51 / 45,808.
- Barna 2024 ("Beyond the P*rn Phenomenon"): 78% of men consume p*rn to some extent; 44% of women view it at least occasionally, ~5 points up on 8 years earlier (as reported by Deseret News, Mar 2026; faith-based publisher — name it).
- Only about 1 in 5 adults (18%) reported feeling much guilt about p*rn use; 54% said it doesn't really bother them (Barna, "P*rn in the Digital Age", 2016). Note: '54%' is also the LADbible stat — watch the 7-day rule.
- In a small study of 121 adults (mean age 27.3), expressive suppression of emotions, psychological distress, male gender and weekly use predicted problematic p*rn use (38.2% of variance); self-esteem, spirituality and age did not (Fiennes & Pontes, Archives of Sexual Behavior, 2026 brief report — small sample, say so).
- In 273 Ecuadorian university students who used p*rn at least 3 days a week, perceived loneliness was positively associated with problematic p*rn use and with psychological distress (Morales-Cevallos et al., Frontiers in Psychology, Sept 2026). Cross-sectional, convenience sample — linked, not causal.
- 2 in 5 (40%) of Britons say they have ever watched p*rn — 60% of men vs 20% of women (Ipsos UK for JOE, online poll of 2,485 adults, 13–18 Feb 2026; porn questions asked of ages 18–75). Same poll: 70% see AI-generated p*rn as a problem.
- When people who saw their own p*rn use as a problem were asked to focus on willpower, mindfulness, awe or a meaningful life after brief exposure, focusing on a meaningful life showed the strongest drop in the urge to keep watching (Todorovic, Huisman & Ostafin, Sexual Health & Compulsivity, 2023, University of Groningen). No % on slides — say "one study, early evidence".
- In a survey of 3,607 young adults (18–35) in Spain, watching physically violent p*rn was linked to lower empathy scores in men and more sexual difficulties (e.g. arousal problems with a partner) in both men and women (Sanz-Barbero et al., Behavioral Sciences, 2025; reported by PsyPost Sept 2026). Cross-sectional — linked, not causal. Keep it non-graphic.
- 10.8% of 296 adults (online Prolific sample) screened positive for probable compulsive sexual behaviour disorder — higher than the 3–6% often reported and the 4.8% in the 42-country International Sex Survey (Grant, Boutouis, Collins & Chamberlain, Frontiers in Psychiatry, May 2025; ISS = Bőthe et al., J Behav Addict 2023). Small, non-representative — say so.
- In a one-year, three-wave study of 4,363 U.S. adults (mean age 50), problematic p*rn use stayed largely stable — most people remained in their initial clinical category — and was robustly linked to anxiety/depression over time (Engelhardt, Geppert, Grubbs et al., Addictive Behaviors, 2025). Self-report; trait-like link, not proof of cause. Use as "it rarely fades on its own".
- In a nationally representative U.S. survey, 24.5% of 18–24-year-olds named p*rn as their most helpful source of information about how to have sex — the most common answer, ahead of partners, friends and health professionals (Rothman, Beckmeyer, Herbenick et al., Archives of Sexual Behavior, 2021; highlighted by the American Institute for Boys and Men, Dec 2026). Cross-sectional. Use the 18–24 figure only — never the under-18 data.
- In 367 heterosexual Australian adults, about 41% of men vs 9.2% of women had used AI-generated p*rn (26% overall); younger age and being male predicted use; relationship and sexual satisfaction didn't (Anderson & Moor, La Trobe, Archives of Sexual Behavior, 2026; via PsyPost, 10 Dec 2026). Small volunteer sample, cross-sectional, exploratory — say so.
- Of Britons who recall making 2026 New Year's resolutions, just 34% say they kept all of them, 40% kept some and 22% broke all; 20% plan resolutions for 2027 (44% of 18–24s) (YouGov, 2,089 GB adults, 14–15 Dec 2026, published 18 Dec 2026). Resolutions in general, not p*rn — say so.
- Of young U.S. men (18–29) who watch p*rn many times a day or more, 43% experience loneliness, 36% feel depressed and 29% are anxious (Institute for Family Studies, "America's Demoralized Men, Part II", Aug 2026; YouGov survey of 2,000 men, fieldwork April 2025). Advocacy-linked group; associations, not causes — say so.
- In 265 couples, men who watched p*rn to avoid difficult emotions reported poorer sexual function and more sexual distress; men who watched out of sexual curiosity reported better sexual function and less distress (Bőthe, Vaillancourt-Morel & Bergeron, Journal of Sex Research, 2022; cross-sectional, self-report — linked, not proven cause).
- In an anonymous online survey of 1,126 U.S. college students (77% women), 45.5% of the 255 men (45.49%) vs 6.7% of women reported clinically significant problematic p*rn use; alcohol problems and depression often co-occurred (Moon, Garos, Kraus & Borgogna, Archives of Sexual Behavior, 2026). One student sample, self-report — say so.
- In a population-weighted cohort of 1,517 young Australian men (18–25, mean age 22.2), 43.2% were at risk for problematic p*rn use and 70.6% endorsed at least one symptom; each extra symptom went with 18% higher odds of more severe depression, and using p*rn to cope with negative emotions with 100% higher odds (Mancini et al., Archives of Sexual Behavior, Dec 2026). Associations, not causes. Note: use the '70.6%' key — '43.2%' collides with the '3.2%' key.
- In a nationally representative two-wave sample of 1,182 Polish adults, 21.7% met the Brief Pornography Screen cutoff; 26.8% of them no longer did at follow-up without formal treatment (spontaneous remission). Higher self-control more than tripled the odds of remission, and remission went with less loneliness and depressive symptoms (Holas & Roczon, Archives of Sexual Behavior, Dec 2026).

## No repeats (user feedback 17-11-26)
The user noticed repeated posts. Before committing, run `python3 check_repeats.py content/<today>-*.json` — it must
print 0 problems. It flags: topic/hook overlap with any earlier carousel, a stat reused within 7 days, a tip already
used in 2+ carousels, and two carousels on the same day sharing a stat or angle. Never reuse a sample or earlier
carousel. When stats run dry, research and add new verified ones to the stats bank rather than reuse.

## Copy rule: name it openly
Every carousel is about **p*rn addiction** and must say so — nobody should have to guess the topic.
- Slide 1 (hook) always contains "p*rn" or "p*rn addiction" ("P*rn" at the start of a sentence).
- At least 2 of slides 2–5 mention p*rn by name; don't hide behind "the habit", "it", "this" or "the screen".
- CTA and captions name it too ("quit p*rn", "p*rn addiction recovery").
- Never write the uncensored word. render.js prints `WARN` lines if any of these are broken — fix them before pushing.

## Make a new day

1. Write three files `content/<YYYY-MM-DD>-<shalini|tanmay|yash>.json`, each with `"date": "DD-MM-YY"`,
   `"owner": "Shalini"|"Tanmay"|"Yash"` and 5 carousels. All 15 topics must be different from each other and from every earlier day.
   Each carousel: one `theme` (single background color `bg` + accents `a1`/`a2`) and exactly 6 slides.
   Slide types: `hook`, `point`, `chain`, `list`, `cta` (always last). `[[text]]` = gradient highlight,
   `<b>` = bold, `\n` = line break. Write "p*rn", never the full word.
2. Remove previous days' image folders first (`git rm -r carousels/*/<old date> Carousel *`); the content JSON
   and captions stay as the record. Then `node render.js content/<file>.json carousels` for each of the three
   files (also rebuilds manifest.json; `node render.js --manifest carousels` rebuilds it alone).
3. Check the console for `WARN overflow`, review the PNGs, write the captions file.
4. Commit and push to `claude/brave-davinci-pbopjl`. The Google Apps Script in `drive-sync/Code.gs`
   (running in the owner's Google account) copies new folders into the Drive folder
   "Rezenit TikTok Carousel" every hour. Yesterday's folders stay until 11 AM IST, then go to the Drive Trash.
   Nothing to upload or delete by hand.

## Topics already used
- 04-11-26: No Nut November Day 7 · 7 signs · 90-day timeline · 1 AM relapse playbook · softcore trap
- 05-11-26: 5 relapse excuses · performance issues at 24 · room/environment design · accountability · 6 benefits of quitting
- 06-11-26: Relapse binge after a slip · HALT (hungry/angry/lonely/tired) · replacement addiction (doomscrolling) · secrecy vs trust in relationships · Day 31 after No Nut November
- 06-11-26 Shalini: urge surfing · boredom trigger · weekends · signs you're healing after a relapse · streak-counter obsession
- 06-11-26 Tanmay: morning routine · confidence & comparison · 4 lies about real relationships · dating while quitting · workout as urge-killer
- 06-11-26 Yash: exam/deadline stress · 3 nightly journaling questions · advice to my 15-year-old self · 4 myths · identity shift ("I don't do that")
- 07-11-26 Shalini: overconfidence / day-5 wave · flatline vs depression (when to get help) · self-compassion vs shame · isolation & building connection · working from home alone
- 07-11-26 Tanmay: extinction burst (urges louder before quieter) · hours p*rn costs per year · disciplined everywhere but here · mental replay / fantasies · therapy isn't weakness
- 07-11-26 Yash: 5 phone settings · 3-second rule for surprise triggers · your "why" · learn a skill for the rest of November · helping a friend who's struggling
- 08-11-26 Shalini: 3 p*rn habits linked to addiction (binge, tab-jumping, tolerance) · relapse starts days before · coming-home trigger · is p*rn addiction real (ICD-11) · p*rn for anxiety relief
- 08-11-26 Tanmay: wanting vs enjoying p*rn · p*rn & sleep loop · telling your partner · p*rn addiction at 30+ · 5-step starter kit
- 08-11-26 Yash: side doors (Reddit, games, anime, image search) · money spent on p*rn · p*rn & procrastination · 5 questions before you open p*rn · incognito/hiding rituals
- 09-11-26 Shalini: 4 CBT tools for p*rn addiction · partner's self-esteem · Sunday-night relapse · why we need to talk about p*rn addiction · a good p*rn-free day routine
- 09-11-26 Tanmay: "dopamine reset" myths · 4 needs p*rn fills · group chats sending p*rn · 4 p*rn blocker loopholes · map your p*rn triggers
- 09-11-26 Yash: breakups & p*rn relapse · travel/hotel rooms · moderation vs quitting · new city loneliness · craving p*rn after a big win
- 10-11-26 Shalini: early exposure (54% by 13) · "I'm not enough" shame cycle · quitting vs recovering · what to say in the first minute of an urge · p*rn & attention span
- 10-11-26 Tanmay: recovery isn't a leaderboard · p*rn addiction in your 20s · reading about it isn't recovery · p*rn shaping your "type" · 10-item urge emergency list
- 10-11-26 Yash: "I'll quit when life calms down" · in a relationship but still watching · women and p*rn addiction · channeling energy after quitting · morning wake-up p*rn trap
- 11-11-26 Shalini: NNN week-by-week timeline · failed NNN (harsh) · 9 signs you're more addicted than you think · only 4–10% seek help (Bőthe 2024) · week 2 of NNN is the hardest
- 11-11-26 Tanmay: 115M visits a day / 13% of searches (stats) · NNN isn't a joke (harsh) · what daily p*rn does 1 week → 5 years · 8 signs you're escaping your life (harsh) · 11 rules for the rest of NNN
- 11-11-26 Yash: NNN halfway check-in (10 questions) · 1 in 10 men (JAMA 2018) · 7 signs you're ready to quit · nobody is coming to save you (harsh) · first 72 hours after an NNN relapse
- 12-11-26 Shalini: 6 signs NNN is working · can't go 12 days = p*rn is the boss (harsh) · 3.2% is millions (Bőthe 2024) · what you get back 1 day → 1 month · 7 things nobody tells you about quitting
- 12-11-26 Tanmay: not tempted, bored (harsh, NNN) · phone in bed +59% insomnia (Frontiers 2025) · 8 signs p*rn is hurting your relationship · NNN plan Day 12 → 30 · brutal audit of what p*rn cost this year (harsh)
- 12-11-26 Yash: 12 things instead of p*rn tonight (NNN) · 5 signs you're about to relapse (NNN) · 1 in 13 young adults (Rhode Island 2025) · p*rn is not self-care (harsh) · p*rn-free year month 1 → 12
- 13-11-26 Shalini: 13 truths (Friday 13th, NNN) · 7 signs you're doing NNN wrong · ICD-11 + 8.6% (stop calling it a habit) · 20 minutes of an urge, minute by minute · what to say to a friend who relapsed
- 13-11-26 Tanmay: peeking isn't NNN (harsh) · 39B searches (P*rnhub 2019) · 9 signs p*rn hurts work/studies · drinks + Friday night (NNN) · "how long until I'm over it" (harsh)
- 13-11-26 Yash: 2 days from halfway (NNN) · 7 signs it's time to talk to someone · little brother 54% by 13 · "last time" dozens of times (harsh) · NNN weekend plan Fri → Mon
- 14-11-26 Shalini: two weeks without p*rn timeline (NNN) · Saturday is p*rn's favorite day (NNN) · 8 signs your brain is healing · "too busy" (harsh, 182h) · 10.3% + 4–10% silence gap
- 14-11-26 Tanmay: quit today, regret on Nov 30 (NNN) · 6 signs you're one night from relapse (NNN) · running on empty, not weak · 13% of searches / 1 in 8 · first 5 minutes after waking
- 14-11-26 Yash: halfway, update your defenses (NNN) · 7 lies during NNN · 8 signs p*rn kills confidence · 15% at 10 or younger · "I'm a guy, it's natural" (harsh)
- 15-11-26 Shalini: halfway 15 days (NNN, harsh) · 7 signs you'll finish NNN · 3 escalation behaviors (Addictive Behaviors 2025) · Sunday 30-minute reset · p*rn as a reward (harsh)
- 15-11-26 Tanmay: half of you wants p*rn back (NNN) · what a just-once relapse costs (NNN timeline) · 8 signs your use is getting worse · "high sex drive" label (harsh) · 90%+ never get help (Bőthe 2024)
- 15-11-26 Yash: second-half NNN game plan · 9 things you'll stop doing · Day 15 still thinking about p*rn (NNN) · 60+ hours a year on one site (P*rnhub 2019) · your excuses are expired (harsh)
- 16-11-26 Shalini: past halfway, p*rn works harder (NNN) · 6 signs you swapped p*rn for another escape (NNN) · parents: 54% by 13 · Monday reset after a bad weekend · p*rn isn't on your side (harsh)
- 16-11-26 Tanmay: week 3 is boring (NNN) · 7 signs you'll stay free after November (NNN) · "just a phase" for years (harsh) · 1 in 12 adults (JAMA 2018) · 10 small wins in month 1
- 16-11-26 Yash: 14 days left, build one thing (NNN) · 8 signs NNN is changing you · phone = p*rn delivery machine (115M/day) · "just curious" (harsh) · what to tell yourself at 1 AM
- 17-11-26 Shalini: 5 excuses partners hear (myth-buster) · 8 things partners feel · NNN debate: watch but don't finish · 42% of young men almost daily (IFS 2026, NNN) · 15 years in, 5 out: 7 lessons (composite)
- 17-11-26 Tanmay: p*rn made you insecure about your body · "I can stop whenever" Day 17 (harsh) · 24 hours after saying no (NNN) · rejection → p*rn · how often is too often: 5 tests (debate)
- 17-11-26 Yash: friends quit NNN, keep going solo · letter to your Day 1 self (NNN) · your boyfriend has a p*rn problem (partners) · p*rn changes how you see women · is p*rn cheating? (debate)
- 18-11-26 Shalini: wet dream isn't a relapse (NNN myth-buster) · NNN in a relationship: 5 things to tell her (partners) · p*rn gap in couples (Willoughby 2016) · daytime urge at work: 5 tips · stop googling "is p*rn bad" (harsh)
- 18-11-26 Tanmay: 7 things for restless hands (NNN) · No P*rn November instead? (debate) · the conversation p*rn lets you skip · 1 in 4 new ED under 40 (Capogrosso 2013) · your excuse at 14/18/22/26 (harsh timeline)
- 18-11-26 Yash: turning points in recovery stories (NNN, composite) · 30-second NNN check-in text · secret p*rn hits your own intimacy (2023 study) · 6 signs p*rn crept into how you talk about women · deleting the app isn't quitting (harsh)
- 19-11-26 Shalini: 36% of daily users lonely (IFS 2024, NNN) · partners: support without babysitting (NNN) · you want to feel nothing, not p*rn · healing vs self-punishment: 7 tells (NNN) · "waiting for the right moment" to tell her (harsh)
- 19-11-26 Tanmay: 3 AM wake-up urge (NNN) · 46% of men weekly / 3 weeks off (JSR, NNN) · the 3-line urge log · 6 signs your partner already knows · "slip" every weekend = schedule (harsh myth-buster)
- 19-11-26 Yash: holiday trips home / childhood bedroom (NNN) · tell people or keep NNN private? (debate) · 3.2–16.6% screening questions (Bőthe 2024) · the "scan" reflex · too tired to train, not for p*rn (harsh)
- 20-11-26 Shalini: 5 mistakes in the last 10 days (NNN) · 6 reasons secrecy keeps it alive (Barna 2024: half say no one knows, 84%) · 6 things p*rn taught you about sex · 3 reasons you'll go back with 10 days left (NNN, harsh) · 7 habits of people who quit for good
- 20-11-26 Tanmay: 4 reasons December is harder (NNN) · 5 reasons p*rn feels normal to Gen Z (Barna 39%/61%) · 5 reasons willpower alone fails (harsh) · 5 ways to clean your feed · 8 questions for your accountability partner (NNN)
- 20-11-26 Yash: 10 reasons to finish NNN · 6 kinds of free help (Bőthe 21–37%) · 6 signs your reason won't last · 4 mistakes that kill streaks (NNN, harsh) · 5 myths about men who don't watch p*rn (harsh)
- 21-11-26 Shalini: 6 lessons from 3 weeks (NNN) · 4 facts about p*rn and ED (JMIR 3,419 men, ~21%) · 3 types of urges (bored/stressed/autopilot) · 5 rules home alone (NNN, harsh) · 5 signs p*rn affects your mental health
- 21-11-26 Tanmay: 5 reasons you're irritable at 3 weeks (NNN) · 4 reasons you keep searching for something new (39B searches) · 6 ways p*rn steals your weekend (harsh) · 4 kinds of friends who make quitting harder · 8 numbers to track for the last 9 days (NNN)
- 21-11-26 Yash: 5 skills built in 21 days (NNN) · 4 things research says about p*rn and your sex life (meta-analysis 138,192) · 6 phrases when negotiating with p*rn addiction (harsh) · 6 p*rn backdoors to delete before NNN ends (NNN) · 6 ways p*rn kills your ambition (harsh)
- 22-11-26 Shalini: 6 rewards for finishing NNN that aren't p*rn (NNN) · 5 bedtime rules (Frontiers 59%) · 5 stages of quitting p*rn · 4 reasons "I'll restart in December" keeps you stuck (NNN, harsh) · 7 things your p*rn addiction doesn't say about you
- 22-11-26 Tanmay: 6 notes to keep from NNN / playbook (NNN) · 6 barriers that keep men silent (Kraus 2016: 14% vs 6.4%) · 4 signs you're not quitting, just feeling better about it (harsh) · 6 relapse myths that turn a slip into a binge · 8 challenges for the last 8 days (NNN)
- 22-11-26 Yash: 4 danger hours (NNN) · 5 myths about who struggles (JAMA 10.3%/7.0%) · 4 signs p*rn hurts your friendships · 4 reasons you're not "fine" just because you haven't watched (NNN, harsh) · 5 overrated hacks for quitting p*rn (cold showers, blockers alone…)
- 23-11-26 Shalini: 5 thoughts in the final week + what to say back (NNN) · 4 risk factors when casual use becomes addiction (Rhode Island 1 in 13) · 5 things therapy actually involves · 5 changes partners notice (NNN) · 4 excuses that sound mature (harsh)
- 23-11-26 Tanmay: 3 reasons the last 7 days matter most (NNN) · 6 things to do in the 10 minutes (P*rnhub 10:28) · 7 truths about p*rn and being a man (harsh) · 3 reasons p*rn feels better than real life · 4 reasons guys lie about finishing NNN (NNN, harsh)
- 23-11-26 Yash: 4 ways to stay off p*rn on a long holiday weekend (NNN) · 6 ways to rebuild your self-image (ESRI 64%) · 6 gym lessons for quitting · 8 lock-screen lines for the last 7 days (NNN) · 5 signs your perfect routine hides a p*rn problem (harsh)
- 24-11-26 Shalini: 5 things to be grateful for after 24 days (Thanksgiving, NNN) · 4 myths about p*rn withdrawal (Fernandez 2023 7-day RCT) · 5 kinds of rest that beat p*rn · 3 things to forgive yourself for (NNN) · 4 ways you make quitting harder (harsh)
- 24-11-26 Tanmay: 5 reasons a Day 24 relapse is your dumbest (NNN, harsh) · 6 skills in the 182 hours p*rn takes · 5 rules for movies and series · 4 ways to handle sexual frustration · 6 people to message before November ends (NNN)
- 24-11-26 Yash: 6 rules for Black Friday weekend (NNN) · "everyone watches p*rn" isn't a reason (Ofcom 18%, harsh) · 4 reasons accountability partners fail · 8 things you won't miss about p*rn (NNN) · 3 mindset shifts that make quitting stick
- 25-11-26 Shalini: 6 things to tell a friend quitting in December (NNN) · 5 conversations couples should have (Willoughby 1,755) · 4 body signals an urge is coming · "not ready to quit" is a lie (harsh) · 5 clues your reason is now your own (NNN)
- 25-11-26 Tanmay: 4 relapse traps on the final NNN weekend (NNN, harsh) · 6 habits that keep you out of the 42% (IFS 2026) · 4 reasons arguments end in p*rn · 6 escape spots when a craving hits at home · 5 promises to make before NNN ends (NNN)
- 25-11-26 Yash: 5 habits to lock in for the last 5 days (NNN) · 4 ways p*rn may cost your grades (23.3% of 614 med students, 2025) · 5 reasons not to quit just for her · 4 tells your NNN is a performance (NNN, harsh) · 6 ways p*rn wrecks your patience
- 26-11-26 Shalini: 7 compliments after 26 days (NNN) · 5 things partners should know about men and p*rn (IFS 2024 ~10% daily) · 6 partner questions answered · 8 words for the guy who quits (NNN) · 6 things you'd notice from the outside (harsh)
- 26-11-26 Tanmay: 5 sweat sessions for the final stretch (NNN) · 5 habits for sexual health (Capogrosso 1 in 4) · 3 triggers you can't avoid · 5 signs you're romanticising p*rn (harsh) · 6 ways to spend the last night of NNN (NNN)
- 26-11-26 Yash: 6 cheap plans for the final NNN weekend (NNN) · 4 ways p*rn sites keep you coming back (115M/day, harsh) · 5 reasons you feel worse after · 4 ways to help your accountability partner finish (NNN) · 7 things to say when friends joke about p*rn
- 27-11-26 Shalini: 4 feelings when NNN ends (NNN) · 3 things an 82,243-person study says (Bőthe 3.2–16.6%, 4–10%) · 6 phone rules for couples · 5 rules for the final 72 hours (NNN) · 6 scapegoats you blame instead of p*rn (harsh)
- 27-11-26 Tanmay: 5 gut-checks before throwing away 27 days (NNN, harsh) · 6 ways to beat holiday loneliness (IFS 36% vs 20%) · 4 differences between guilt and shame · 4 fears about quitting and the truth · No Nut November → No P*rn December (NNN)
- 27-11-26 Yash: 3 curveballs — sickness, cancelled plans, bad news (NNN) · 5 warning flags your weekly use is creeping up (JSR 46%, harsh) · 4 reasons urges hit harder in winter · 5 skills for December (NNN) · 5 cheap things to buy that make quitting easier
- 28-11-26 Shalini: 5 things to tell your partner when NNN ends (NNN) · 5 relationship habits (Ipsos 2025 62% of men 18–34) · 5 things to say instead of "I'm fine" · 4 signs NNN changed your phone use (NNN) · 6 harmless-looking habits that keep p*rn close (harsh)
- 28-11-26 Tanmay: 7 things December-you will thank you for (NNN) · 5 steps to recruit an accountability ally (Barna 84%) · 6 small daily choices · 4 lies behind "I'll quit when I'm in a relationship" (harsh) · 7 moves before Monday (NNN)
- 28-11-26 Yash: 6 things on the morning of Day 30 (NNN) · 4 facts that make it a real health issue (ICD-11) · 5 obstacles introverts face · 4 types of guys at the end of NNN (NNN, harsh) · 6 signs your evenings are built for p*rn
- 29-11-26 Shalini: 7 honest answers to "was it worth it?" (NNN) · 4 lessons for couples (meta-analysis 138,192) · 4 steps for the partner when he slips · 4 mistakes the day after a challenge ends (NNN) · 5 things you'd never accept from a friend (harsh)
- 29-11-26 Tanmay: 7 questions before your next goal (NNN) · 5 ways your search bar leads back (Ogas 13%) · 6 rules for gaming at night · 6 cheap date ideas for couples rebuilding · 3 things NNN can't do for you (NNN, harsh)
- 29-11-26 Yash: keep your NNN group chat going (NNN) · 4 reasons p*rn use keeps rising (Barna 55%→61%, harsh) · 6 signs you're recovering, not just abstaining · 4 truthful replies to "how was your month?" (NNN) · 5 layers of friction
- 30-11-26 Shalini: 5 ways partners help him after NNN (NNN) · 6 gentle moves to nudge someone toward help (Kraus 6.4%) · 4 things if you didn't finish NNN (NNN) · 5 clues you're ready to mentor someone · 5 reasons you keep "starting Monday" (harsh)
- 30-11-26 Tanmay: Day 1 vs Day 30, 5 differences (NNN) · 5 things that help when urges feel out of control (JAMA 10.3%) · 6 tells you've settled for comfortable (harsh) · 4 ways to use your commute · 6 commitments for Day 31–60 (NNN)
- 30-11-26 Yash: 4 benefits of staying off p*rn quietly (NNN) · 3 reasons "how often" is the wrong question (JMIR 3,419) · 5 boundaries for dating apps · 3 things to stop saying now NNN is over (NNN, harsh) · 6 values to build your life around
- 01-12-26 Shalini: 5 party-season moves · 4 ways p*rn lowers life satisfaction (ESRI 64%) · 5 gifts for a friend giving up p*rn · 4 steps to keeping your word to yourself · "New Year, new me" won't work (harsh)
- 01-12-26 Tanmay: 5 rules for holiday drinking · 5 trade-offs of staying up scrolling (Frontiers 59%) · 6 things you'd stop if you took it seriously (harsh) · 5 ways to deal with family stress in December · 5 signs quitting is becoming your lifestyle
- 01-12-26 Yash: 5 things if you might be the 1 in 13 (Rhode Island) · 5 ways to stay accountable over the holidays · 6 times you chose p*rn over something better this year (harsh) · 7 things for your year-end review · 4 morning habits
- 02-12-26 Shalini: 4 things a 2025 meta-analysis says (Chew 4.0% vs 1.0%) · 5 signs downtime became p*rn time · 6 ways to make your bedroom p*rn-free · 3 conversations before December gets busy · 5 excuses that only sound smart (harsh)
- 02-12-26 Tanmay: 4 ways endless searching keeps it alive (39B) · 5 lessons from relapses past day 60 · 6 things with an extra hour a day · 4 blind spots about your own use (harsh) · 5 small weekly rewards
- 02-12-26 Yash: 4 stages of the 10 minutes after saying no (10:28) · 5 signs p*rn leaks into your workday · waiting for January is a trap (harsh) · 7 quick wins for week 1 · 4 kinds of loneliness p*rn pretends to fix
- 03-12-26 Shalini: 4 fears women have about a partner's use (Wheatley ~1 in 3) · 5 ways a p*rn gap hurts couples (Willoughby 1,755) · 6 replacements for the p*rn "reward" · 5 December boundaries · 4 ways you still feed the habit without watching (harsh)
- 03-12-26 Tanmay: 5 reasons p*rn hits young men hardest (IFS 42%) · 6 phrases to stop using · 4 signs you need more than a blocker (harsh) · 5 weekend week-prep steps · 7 changes by Day 60
- 03-12-26 Yash: 4 things a 7-day break study found (Fernandez 2023) · 5 clues your mate is quietly fighting p*rn · 6 things to tell your younger self · 4 holiday travel traps (harsh) · 5 ways to bring up p*rn with your doctor
- 04-12-26 Shalini: 5 barriers to getting help (Bőthe 21–37%) · 4 kinds of "just checking" · 6 ways to make your phone boring · 5 things to say after a hard day · 4 times "I deserve it" is the craving (harsh)
- 04-12-26 Tanmay: 4 facts on erections and p*rn for under-40s (Capogrosso 1 in 4) · 5 ways to beat boredom on winter evenings · 6 tells you hide in p*rn when goals get hard (harsh) · 4 guardrails at your parents' place · 5 cues to retire the day counter
- 04-12-26 Yash: 5 reasons young men worry they can't quit (LADbible 49%) · 4 ways to stop the "one more video" spiral · 5 p*rn myths about women (harsh) · 4 ways to use music against urges · 4 athlete habits
- 05-12-26 Shalini: 5 ways loneliness and p*rn feed each other (IFS 36%) · 6 signs your partner is really trying · 5 evening rituals · 4 things after a weekend slip · 5 tells you guard p*rn like treasure (harsh)
- 05-12-26 Tanmay: "only weekly" still counts (JSR 46%) · 6 two-minute interrupts · 4 reasons your "type" keeps changing (harsh) · 5 guards for Saturday mornings · 7 things men say they got back
- 05-12-26 Yash: 5 signs you've slipped into daily use (IFS ~10%) · 5 fidget fixes for restless hands · 6 weekend excuses (harsh) · 4 attention drills · 5 things to say to "just this once"
- 06-12-26 Shalini: 5 conversations that rebuild intimacy (Ipsos 62%) · 4 TikTok claims about quitting to doubt · 6 lines for the first hour after discovery · 5 cosy winter rituals · 4 ways you act surprised every relapse (harsh)
- 06-12-26 Tanmay: 4 tricks behind 115M visits a day · 5 monk-mode mistakes · 6 phrases before a relapse (harsh) · 5 signs it's p*rn, not libido · 7 screen-free weekend ideas
- 06-12-26 Yash: 4 reasons ICD-11 matters · 5 ways outgrowing p*rn is part of becoming a man · 6 rules for the laptop at night · can't "just moderate" (harsh) · 5 December peace protectors
- 07-12-26 Shalini: 5 ways to be the one person who helps (Barna 84%) · 4 ways shame keeps p*rn going · 6 quick night resets · 4 ways to tell a family member · "I'm just stressed" isn't the full story (harsh)
- 07-12-26 Tanmay: 5 search habits that lead back (Ogas 13%) · 6 readiness checks for 90 days · 5 regrets at 35 (harsh) · 4 people every recovery crew needs · 7 small daily proofs you're changing
- 07-12-26 Yash: 6 habits for Gen Z men (Barna 39%) · 5 ways to rebuild after a month of failing · 6 things you're really craving · 4 ways to handle gym triggers · 5 signs your recovery needs structure
- 08-12-26 Shalini: 5 reasons women struggle in silence (JAMA 7.0%) · 4 holiday conversations with your accountability partner · 6 self-care swaps · 5 red flags it's therapist time · 4 ways you hand p*rn the win before the night (harsh)
- 08-12-26 Tanmay: "it's normal" doesn't make it harmless (Ofcom 18%) · 5 moves for the work Christmas do · 6 things hiding behind "I'm just bored" (harsh) · 4 ways to handle a partner who still watches · 7 things in a relapse prevention plan
- 08-12-26 Yash: 5 study habits (23.3% med students) · 4 December calendar traps · 6 jobs you think p*rn does (harsh) · 5 Day 1 mantras · 5 safeguards for shared laptops and TVs
- 09-12-26 Shalini: 4 emotions linked to p*rn struggles (Sheikhi 2026, 121,728) · 5 steps to rebuild trust after a confession · 4 ways holiday grief pulls you toward p*rn · 6 ways to mark 100 days · 4 lies you tell the mirror the morning after (harsh)
- 09-12-26 Tanmay: 5 facts about feeling addicted (Grubbs 2019 11% of men) · 7 things former smokers know · 4 breathing drills for urges · 6 hard truths about holiday-mode binges (harsh) · 4 online shopping traps
- 09-12-26 Yash: 6 things to check with a counselor (Kraus 6.4%) · 5 fixes for skin hunger / touch-starved · 8 questions for a relapse post-mortem · 3 reasons your hidden stash has to go (harsh) · 5 tells perfectionism is wrecking your comeback
- 10-12-26 Shalini: 5 reasons daily p*rn leaves you feeling like a failure (IFS 2026 63%) · 4 truths for partners asking "is it my fault?" · 4 ways values-guilt feeds the cycle · 5 ways to support a partner in therapy · "it's just fantasy" (harsh)
- 10-12-26 Tanmay: 5 reasons young men want tighter limits (AEI two-thirds) · 4 facts about AI p*rn (harsh) · 5 tactics in a shared room/dorm · 6 steps for a p*rn-free New Year's Eve · 5 truths your screen time report shows (harsh)
- 10-12-26 Yash: 5 links between bad sleep and p*rn (Rhode Island 1 in 13) · 4 fitness-feed traps · 8 boring habits · blaming the algorithm (harsh) · 5 benefits of volunteering
- 11-12-26 Shalini: 6 rules for fighting fair about p*rn (1 in 5 couples, 2021 couples survey) · 8 clues you're recovering from his p*rn betrayal · 4 ways p*rn comparison shapes women's body image · 5 ways through the longest nights (solstice) · 4 hard facts for adults who say they can handle it (harsh)
- 11-12-26 Tanmay: the p*rn she doesn't know about (37% of men, harsh) · 5 ways to handle urges on night shifts · 3 problems with your secret alt account (harsh) · 4 cues to join a recovery group · 7 things for the dead week (Dec 27–31)
- 11-12-26 Yash: 5 rough patches in the first weeks off (Dwulit 72.2%) · 6 tactics for students home on winter break · 3 checks before you "test yourself" (harsh) · 7 ways to reconnect with old friends · 5 signs your accountability partner is too soft
- 12-12-26 Shalini: 6 motives behind p*rn use (Hungarian 890-adult study) · 5 things to say to a friend whose partner is hooked · 7 festive traditions for evenings · 4 ways to handle surprise memory triggers · "he's a good guy, it's just p*rn" (harsh)
- 12-12-26 Tanmay: 5 signs p*rn may be masking depression (Walther 2025, 265 men) · waiting to feel motivated (harsh) · 4 kinds of fake productivity · 6 rules for Christmas Day · 4 reasons a sports team helps
- 12-12-26 Yash: 4 reasons quitting with no plan fails (Fernandez 2023, ~half slipped) · "I watch less than most guys" (harsh) · 6 skills that make you a better boyfriend · 5 Discord/online boundaries · 7 reading habits
- 13-12-26 Shalini: 6 things if you've tried to stop and couldn't (Recovery.com 68%) · 4 ways to explain p*rn addiction to someone who doesn't get it · 12 daily dares till Christmas · 4 rituals after work · "I'll stop when it gets bad" (harsh)
- 13-12-26 Tanmay: "I've never actually tried" (Barna 9%, harsh) · 6 takeaways from Dry January · 5 steps after lying to your accountability partner · 4 red flags your circle is too shallow · 5 ways to use your competitive streak
- 13-12-26 Yash: 5 traps of paid creator subscriptions (Ipsos 16% vs 5%) · "nobody's business" (harsh) · 6 cooking perks · 4 rules for AI chatbots/companion apps · 7 tactics for job hunting
- 14-12-26 Shalini: 4 findings on p*rn and low mood (Engelhardt 2026, 2,806) · 4 moves when he won't admit his p*rn problem · 7 New Year's resolutions · 5 ways new parents can quit · 6 harsh truths about scrolling "just to unwind" (harsh)
- 14-12-26 Tanmay: 4 signs your worry is worth acting on (LADbible 54%/49%) · 5 hard facts for guys waiting for a new flat (harsh) · 6 ways for long-distance relationships · 7 lessons from chess · 8 settings for a new phone
- 14-12-26 Yash: 5 ways to rebuild real-life desire (meta-analysis 138,192) · "p*rn is not that deep, bro" (harsh) · 6 signs old passions are coming back · 4 habits at 1 AM alone · 5 tips for night owls
- 15-12-26 Shalini: 5 takeaways from Britain's biggest sex survey (Natsal-4 81% / 36.6%) · 6 moves to like who you see in the mirror · 7 journal prompts for week one · 5 ways to keep p*rn out of a hotel stay · "p*rn doesn't affect my relationship" (harsh)
- 15-12-26 Tanmay: "most people watch" doesn't make it fine (Barna 61%, harsh) · 6 ways when it's dark by 5 PM · 5 boxing rules for cravings · 6 checks before you install a new app · using p*rn to fall asleep (harsh)
- 15-12-26 Yash: 4 reasons AI p*rn could hook you faster (La Trobe 2026, 26%) · rewarding a good week with p*rn (harsh) · 6 swaps for your lunch-break scroll · 7 reasons to get outside daily · 5 lessons from a near-miss
- 16-12-26 Shalini: 4 conversations for women who fear they can't compete with p*rn (Willoughby 1,755) · 6 ways to tell your therapist · 5 rituals for Christmas Eve · 4 moves when a film scene sets off urges · deleting your history ≠ fresh start (harsh)
- 16-12-26 Tanmay: 6 myths that stop guys getting support (Bőthe 4–10%) · 5 anchors for a blank week off work · calling p*rn "self-care" (harsh) · 5 marathon truths · 6 texts for your accountability partner
- 16-12-26 Yash: 5 reasons you might not see your own problem (Széll 2026, 63.7%) · the "last time" that never is (harsh) · 7 skills to learn this winter · 5 rules for heartbreak · 6 prompts for a weekly recovery call
- 17-12-26 Shalini: 4 lessons from tracking 309 couples (Bőthe 2026) · 7 questions before moving in with someone quitting · 5 ways to quiet p*rn guilt at the Christmas table · 8 lines for a craving card · p*rn as escape from hard talks (harsh)
- 17-12-26 Tanmay: 6 red flags p*rn is running the show (JAMA 10.3%) · telling no one you're quitting (harsh) · 6 lessons from cold plunges · 5 replies when a mate admits he's struggling · 6 driving rules for urges
- 17-12-26 Yash: 6 first steps for guys who want help (Kraus 14% / 6.4%) · "I can stop anytime" (harsh) · 6 lessons from speedrunners · 5 things for a day-1 letter to yourself · 4 quiet wins in recovery
- 18-12-26 Shalini: 4 bedroom truths for women whose partner watches p*rn (Capogrosso 1 in 4) · 6 ways to stop checking his phone · 5 signs you're people-pleasing your way into p*rn · 6 things before telling your partner you relapsed · Christmas as a free pass (harsh)
- 18-12-26 Tanmay: 5 things an Irish study found (ESRI 64%) · "my girlfriend doesn't mind" (harsh) · 5 language-app tricks · 4 fasting rules for cravings in waves · 5 blocker blunders
- 18-12-26 Yash: 5 personality traits linked to problem use (Akbari 2026, 45,808) · "just a phase" (harsh) · 6 lessons from climbing · 5 things for the last week of the year · 6 tiny victories in month one
- 19-12-26 Shalini: 4 truths for women quietly fighting p*rn (Barna 2024 44%) · 7 kind replies to your inner critic · 6 gentle ways to restart after a binge · 5 things a good counselor will ask · relying on willpower alone (harsh)
- 19-12-26 Tanmay: 4 problems with feeling bad but never changing (Barna 2016 18%) · "just to see what's new" (harsh) · 6 lessons from fixing a car · 7 plans for a solo Saturday · 6 jobs for your phone
- 19-12-26 Yash: 4 reasons men may struggle more (Chew 4.0% vs 1.0%) · "it's free, so what's the harm" (harsh) · 6 lessons from fishing · 5 boundaries with mates who send explicit links · 6 drills to sharpen attention
- 20-12-26 Shalini: 4 signs of real honesty when he says he's quitting (Wheatley ~1 in 3) · 5 ways to keep recovery private at family gatherings · 4 replies when he confesses a slip · 6 Boxing Day traps · "I only watch the soft stuff" (harsh)
- 20-12-26 Tanmay: 5 habits that make daily p*rn feel normal (IFS 42%) · "too busy to have a problem" (harsh) · 5 lessons from a hangover about binges · 4 ways to handle a craving in the car · 5 ways to stop p*rn stealing your mornings
- 20-12-26 Yash: 5 signs you're bottling feelings (Fiennes & Pontes 2026, 121 adults) · the guy who "doesn't need help" (harsh) · 6 lessons from skateboarding · 4 rules for house-sitting · 5 skills that matter more than a streak
- 21-12-26 Shalini: 5 signs isolation is fuelling the habit (Morales-Cevallos 2026, 273 students) · 6 reminders for the longest night (solstice) · 4 mistakes partners make checking his phone · "I deserve p*rn after this year" (harsh) · 7 small wins worth celebrating
- 21-12-26 Tanmay: 5 rough feelings after quitting (Dwulit 72.2%) · 6 rules for a long train/flight home · "I only relapse when I've been drinking" (harsh) · 6 things a guitar teaches · 6 ideas when you work over Christmas
- 21-12-26 Yash: 4 ways p*rn may mask low mood (Walther 265) · the "favourites" folder (harsh) · 6 lessons from cooking the family meal · 5 reasons a cold winter walk kills a craving · 4 conversations with your brother or best mate
- 22-12-26 Shalini: 5 things couples should know when only one partner watches (Ipsos 2026 60% vs 20%) · 6 journal prompts for the last 10 days of the year · 4 signs you're carrying his secret alone · comparing your use to someone worse (harsh) · 7 ways to calm your body when shame hits
- 22-12-26 Tanmay: 5 ways p*rn after midnight may wreck your workday (23.3% med students) · "I'll just cut down" (harsh) · 6 things a couch-to-5K plan teaches · 4 mistakes in the first 48 hours · "I only watch because I'm single" (harsh)
- 22-12-26 Yash: 5 reasons cutting back feels harder (LADbible 49%) · 6 fidget tools that interrupt cravings · "I'm only hurting myself" (harsh) · 5 lessons from a broken New Year's resolution · 4 reasons urges spike when overtired
- 23-12-26 Shalini: 4 urge strategies researchers tested (Todorovic 2023, meaningful life) · 5 lines when family asks why you seem off · 5 thoughtful presents for a partner leaving p*rn · staying silent to keep the peace (harsh) · 7 short mantras that interrupt an urge
- 23-12-26 Tanmay: 4 findings over 2 years on p*rn and depressive symptoms (Engelhardt 2,806) · saving your quit for January (harsh) · 6 lessons from a video game boss fight · 5 moves after Christmas dinner · 4 bathroom phone mistakes
- 23-12-26 Yash: 6 ways weekly turns into daily (JSR 46%) · "everyone jokes about p*rn" (harsh) · 6 lessons from assembling furniture · 5 myths about "superpowers" after quitting · 4 clues it's time for a teammate
- 24-12-26 Shalini: 4 reasons quitting solo keeps failing (Recovery.com 68%) · 5 ways to protect your peace on Christmas Day · 6 quiet clues your heart is mending · monitoring his streak instead of living (harsh) · 7 gentle affirmations for 25 December
- 24-12-26 Tanmay: 4 wake-up calls in the Lancet's 81% finding (Natsal) · 4 risky moments on Christmas Day · pausing recovery for the festive season (harsh) · 6 driving test lessons · 5 smart buys with Christmas cash
- 24-12-26 Yash: 4 ways violent p*rn may affect your real sex life (Sanz-Barbero 3,607) · scheduling one final session on Christmas Eve (harsh) · 6 trail lessons from a summit hike · 7 cosy Christmas Eve activities · 5 steps after a holiday slip
- 25-12-26 Shalini: 4 reasons he may want help but hasn't asked (Kraus 14% vs 6.4%) · 5 feelings women describe after Christmas · 6 boundaries before the new year · pretending everything's fine for the photos (harsh) · 6 gentle goals for January
- 25-12-26 Tanmay: 4 truths about p*rn and erections (JMIR 3,419) · "I was good all Christmas, I've earned it" (harsh) · 6 lessons from a Christmas cracker joke · 5 escapes from the couch after Christmas · heartbreak as your excuse (harsh)
- 25-12-26 Yash: 5 facts about compulsive sexual behaviour (Grant 2025, 10.8%) · bored at my parents' house (harsh) · 6 untangling tips for fairy lights · 6 ways to reset sleep after Christmas · 4 signs recovery is stronger than last Christmas
- 26-12-26 Shalini: 4 questions for couples whose habits don't match (Willoughby 1,755) · 6 signs his apology is real · excuses to friends for his secret (harsh) · 7 rituals to close a hard year · 5 ways to handle NYE when trust is fragile
- 26-12-26 Tanmay: 4 lessons from the 11% of men (Grubbs 2019) · 6 blunt warnings for a 2027 quit resolution (harsh) · 5 rules from learning a language · 7 restrictions to switch on tonight · 4 tactics from a football manager
- 26-12-26 Yash: 4 reasons p*rn problems rarely fade on their own (Addictive Behaviors 2025, 4,363) · family drama as a relapse excuse (harsh) · 6 shopping traps in the Boxing Day sales · 5 signs anxiety and p*rn feed each other · 4 plans for Sunday & Monday 27–28 Dec
- 27-12-26 Shalini: 5 reasons women who watch hide it more (Barna 44%) · 6 phrases to stop telling yourself after finding it · lowering your standards so his habit seems normal (harsh) · 7 writing exercises to start 2027 · 5 ways to stop measuring your body against p*rn
- 27-12-26 Tanmay: 5 facts behind the 3.2% at risk (Bőthe 2024, 42 countries) · a girlfriend won't cure it (harsh) · 6 lessons from restoring an old car · 5 traps on 31 December · 7 reflections for the evening before Monday
- 27-12-26 Yash: 4 reasons p*rn is a terrible sex teacher (Rothman 2021, 24.5%) · hidden stash "just in case" (harsh) · 6 snowman building tips · 6 hobbies to try in January · 4 conversations with mates before New Year
- 28-12-26 Shalini: 4 things couples miss when it becomes a fight (Wheatley 1 in 5 / 37%) · 6 gentle ways to support him in month one · hoping he'll quit because you asked nicely (harsh) · 5 clues it's time for couples counselling · 6 texts to send a friend at night
- 28-12-26 Tanmay: 4 reasons men use AI p*rn more (Anderson & Moor 2026, 41% vs 9.2%) · back to work drained from late night use (harsh) · 6 Dry January lessons · 5 rules for your first Monday back · 4 types of loneliness
- 28-12-26 Yash: 4 reasons shame keeps it going (Sheikhi 121,728) · scrolling thumbnails and calling it not p*rn (harsh) · 6 lessons from a long train journey · 7 rules for a phone-off hour each night · 8 things to be proud of from 2026
- 29-12-26 Shalini: 4 reasons your partner might deny it's out of control (Széll 63.7%) · 5 reactions you never need to say sorry for · saying "it doesn't bother me" when it does (harsh) · 7 friendship habits that help women heal · 6 signs your own sleep is suffering
- 29-12-26 Tanmay: 4 warnings for young men in the 64% (ESRI) · planning a New Year's Day "reset" (harsh) · 6 things a swim coach would say · 5 rules for a big night in on 31 December · 7 clues you've had enough heading into 2027
- 29-12-26 Yash: 4 reasons only a third keep their goals (YouGov 34%) · "I'll watch less in 2027" (harsh) · 6 fireworks facts that mirror cravings · 5 ways to use the quiet days before New Year · 8 routines of men who stay off it all year
- 30-12-26 Shalini: 5 moods to expect from him while he gives up p*rn (Dwulit 72.2%) · making his recovery your 2027 project (harsh) · 5 signs you've grown stronger this year · 6 ways to face midnight single after betrayal · 4 honest checks before taking him back
- 30-12-26 Tanmay: 4 warning signs in new data on heavy use (IFS 43% lonely / 36% depressed) · ringing in 2027 alone with p*rn (harsh) · 6 lessons from a darts match · 7 phrases for midnight on 31 December · 5 ways to waste 1 January
- 30-12-26 Yash: 4 reasons late night screens set you up (Frontiers 59%) · "I'll start fresh after the hangover" (harsh) · 6 countdown clock truths · 8 questions for your 2027 plan · 5 small ways to celebrate NYE
- 31-12-26 Shalini: 4 reasons his silence about stress keeps a p*rn habit alive (Fiennes & Pontes 121) · 6 habits to drop before midnight · keeping his secret from your own therapist (harsh) · 5 ways to explain it to your best friend · 5 shared screen rules after a breach
- 31-12-26 Tanmay: 4 reasons flat mood and p*rn use deserve a look (Engelhardt 2,806) · posting 2027 gym goals but hiding p*rn (harsh) · 6 lessons from a fresh notebook · 7 things for the first hour of 2027 · 5 ways quitting could change dating
- 31-12-26 Yash: 4 signs you watch to escape (Bőthe 265 couples) · blaming 2026 for your habit (harsh) · 6 lessons from planting bulbs in winter · 6 people to thank before midnight · 7 small vows for 2027
- 01-01-27 Shalini: 4 things about secret p*rn use and closeness (Vaillancourt-Morel 2023) · "one last chance" on New Year's Day (harsh) · 6 gentle healing goals for 2027 · 7 things to say when family asks "how are you two?" · 5 signs he's serious this year
- 01-01-27 Tanmay: 3 warnings as 45.5% of college men report problematic use (Moon 2026) · relapsed before 2027 was a day old (harsh) · 6 lessons from a cold plunge · 6 home screen rules · 4 prompts to find your real why
- 01-01-27 Yash: 5 facts on how common p*rn is (JSR 46% weekly) · same resolution as last year (harsh) · 6 things a supermarket checkout line teaches · 7 swaps for the first weekend of 2027 · turn one midnight into a full week
- 02-01-27 Shalini: 4 reasons his habit affects more than him (Ipsos 54%) · waiting for him to "feel ready" (harsh) · 6 small acts of self-respect · 7 quiet clues your limits are holding · 5 ways to handle the first weekend when trust is low
- 02-01-27 Tanmay: 4 red flags from 1,517 young Aussie men (Mancini 70.6%) · "I'll focus next week" excuse (harsh) · 6 truths from L plates and driving tests · 8 things to pack for Monday back at work · 5 questions your best mate would ask
- 02-01-27 Yash: 4 things about people who recover on their own (Holas 26.8%) · 6 reality checks for "p*rn has no hold on me" (harsh) · 6 lessons from a jigsaw puzzle · 7 cosy plans for a night on the sofa · 5 reasons control is a muscle

## Archive: Reddit inspiration (retired 19-11-26 — did not perform; reference only)
Threads: r/AskMen "What are some signs of an actual p*rn addiction?" (149 comments), r/whatdoIdo "boyfriend has a
p*rn addiction, what do I do?" (557 upvotes, 2K comments), r/selfimprovement "How I made the p*rn addiction go away",
r/PornAddiction confessions ("destroyed my marriage", "led me to something I regret"), r/PornIsMisogyny.
What makes them land — copy the *patterns*, never quote usernames or reproduce posts word for word:
1. **Real-world tests, not theory.** Top AskMen answers were concrete: "choosing p*rn over a willing partner",
   "can't stay aroused with a real person" (top comment), "watching it at work / while driving", "multiple times a
   day", "if it interferes with your life", "a constant fight against your own mind". Make "signs" carousels this
   specific and blunt.
2. **The partner's side is huge.** The girlfriend thread got 2K comments. Partners' questions: Is it my fault? Why
   does he hide accounts? Why does he get defensive? Should I stay? Make carousels *for partners* (Shalini's account
   suits this) and *for men about what partners feel*. Thread insight: "the addiction is one thing — getting
   defensive and dismissive when confronted is another." Don't tell people to leave or stay; give questions/signs.
3. **Excuses called out.** "I watch it for your safety", "it's private, nothing to do with you", "it's just a
   phase", "I can stop whenever" — commenters tore these apart. Turn each into a harsh myth-buster.
4. **First-person recovery voice.** "How I made it go away" style: honest, specific, a turning point ("I realised it
   wasn't p*rn I wanted, it was connection"). Write some carousels as an anonymous composite "what recovered guys
   say" — never present it as one real person's story or invent quotes as real.
5. **Comfort doesn't create change.** "We don't change unless we're uncomfortable"; "rock bottom is usually the
   catalyst"; "replace the habit, one day at a time". Good harsh-but-hopeful lines.
6. **Consequences escalate.** Confessions about broken marriages and regret drew big engagement. Use the *idea*
   (p*rn quietly costs relationships, trust, self-respect) — no graphic or illegal-content details, ever.
7. **Debate hooks drive comments.** "How often is too often?", "Is it cheating if you're in a relationship?",
   "Is it OK if your partner is fine with it?" — ask the question on slide 1, give a clear take, invite replies.

### Round 2 — threads that went big (user says these worked "like crazy"; adapt them, they travel to IG/TikTok)
- **"I overcame 16 years of p*rn addiction, clean for 6 years" (r/PornAddiction, 136↑).** Format = long-haul
  recovery story: started at 14 when the internet got fast → escalated through his 20s → symptoms list (social
  anxiety, performance problems, brain fog, insomnia, numbing with weed, constant lying) → his marriage ended
  *"not because of the p*rn, but because I lied"* → lessons: hiding keeps it alive; transparency is freedom;
  grace and forgiveness free you from shame. Comments asked "what's life like 6 years later?" → answer: real
  relationship, no more performance issues, own business. → Make "X years in, Y years out: what I learned"
  carousels (composite voice) and "what life looks like after quitting" carousels. Hiding/lying > the act itself.
- **"How I made the p*rn addiction go away" (r/selfimprovement, 563↑ — the biggest).** The turning point:
  *"It's ALL THE SAME. It doesn't matter how many videos, how many different people, or how much you pay — it
  never gives you what you actually want."* He'd spent thousands on custom content and realised every "type" he
  chased mirrored a feeling he was avoiding. What he really wanted was connection — someone to say he's good
  enough. Urges faded in ~2 weeks after that realisation. Top comments: "It's a search for connection" (78↑),
  "P*rn isn't really about sex — it numbs underlying pain" (60↑), "P*rn is a coping mechanism, a symptom of
  something else" (30↑). → The single strongest angle: **what you're really looking for isn't p*rn.** Use it
  often, in different words: chasing novelty never lands; your "type" points to the feeling you avoid; paying more
  doesn't fill it.
- **"People with p*rn addiction, this may help u" (r/PornAddiction, 201↑).** Plain numbered tips that anyone can do
  tonight: (1) urge hits → phone down, stare at a wall for 10–20 min and do nothing; (2) **reset your feed** —
  deliberately search wholesome/cute/funny content so the algorithm stops serving suggestive posts; (3) use a
  blocker; (4) have a purpose: *"I love someone and I don't want them to see me as an addict."* A top comment:
  the feed reset is underrated — people quit p*rn but keep every soft trigger in their feed; outside reasons beat
  willpower. → Short, practical, numbered "do this tonight" carousels are highly saveable.
- **r/PornIsMisogyny caption post (326↑).** Angle: p*rn trains contempt and objectification, and partners feel it —
  insecurity, comparing their bodies, feeling targeted. → Carousels on how p*rn changes the way you see women and
  how partners experience it. Keep it about the viewer's habit, never shame performers or women.
- **"My p*rn addiction led me somewhere I never imagined" (r/PornAddiction).** The *lesson only*: escalation can take
  you places you never thought you'd go, and the shame afterwards can feel unbearable. NEVER reference minors,
  illegal content or details. If a carousel touches despair or hopelessness, include: "If you're thinking about
  hurting yourself, contact a crisis line or emergency services now."

