# CWhereUCheaper ongoing cloud video campaign

Owner-authorized promotion for https://www.cwhereucheaper.co.za.

Three distinct videos daily, each published to TikTok @cwhereucheaper.co, YouTube @CwhereUcheaper and the existing CwhereUcheaper Facebook Page. Publication slots: **08:00, 12:30 and 18:30 SAST**, starting 8 November 2026 and continuing until paused. These are trial times, not proven audience peaks. GitHub scheduled runs can be delayed.

## Daily mix (from 19 December 2026)

Owner, 17 Dec 2026. Each day: **08:00** today's top price drops from /savings in one video (made the evening before, `mix_deals.py`); **12:30** *Susie the Shopper*, one episode a day (made in advance, `mix-library/susie-epNN.mp4`); **18:30** No. 21 Paper Lane and The Drop Club (Brightnook) on alternate evenings (`mix-library/`). The 15:00 Drop Club posts stop from 19 Dec. Slot choice and captions: `daily_mix.py`; library list: `mix-library.json`. A Susie slot waits (warning, nothing posted) when its episode file is not in the library yet.

## Content

The original 90 scripts, exact 8 November–7 December mapping, captions and tracking links are preserved. From 8 December, monthly JSON plans supply content. The factory combines curated evergreen shopping lessons with varied original hooks, reminders and calls to action. No paid text API is used. These are controlled variations of reviewed educational material; no daily live market research or unconstrained AI writer is claimed. Scripts make no unverified retailer price, stock, discount or savings claim.

Saved monthly plans have three complete slots per calendar day, unique narration, unique monthly titles and a checksum. Earlier planned narration is excluded from new batches. Current and following month are prepared automatically and saved to this repository. Existing plans remain frozen. A missing or corrupt plan stops publication rather than recycling the first 90. Content selected for a slot is also frozen in its release ledger.

## Creation and publishing

The existing Reels creator produces 25-second 1080×1920 videos with Emma narration and original motion graphics. No music, stock media or browser capture is requested. The workflow respects the guest three-per-day allowance, validates video and narration, then supplies intended-public MP4 files to Buffer. Supported AI flags are set for TikTok/YouTube; Facebook uses its native Reel type. Captions retain the disclosure.

Preparation checks run at **06:53, 11:23 and 17:23 SAST**, plus every two hours at minute 13. They fill future slots 2–48 hours ahead rather than relying on a same-day trigger. Publication checks remain **08:20, 12:50 and 18:50 SAST**. Rendering is bounded to 20 minutes and each workflow to 40 minutes (28 until 6 Dec 2026, when a cut-off render left the 3 Dec 12:30 slot empty). No campaign end-date or automatic end-date disable remains. Service quotas, valid access and provider availability still apply. No laptop or new recurring subscription is required.

## Reconciliation and weekly review

Publishing checks cover the last seven calendar days. API requests are date-filtered so a growing lifetime history does not exhaust the bound. Historical release ledgers remain available. Exact channel identity, late-slot refusal, pending-send duplicate protection and MP4 validation remain enforced. A missed earlier slot is reported without preventing the next distinct video. Uncertain sends stop for reconciliation instead of blind retries.

Every **Sunday at 19:10 SAST**, an optional review reads Buffer post metrics. It ranks only within the same channel and needs at least three comparable posts aged 48 hours, with metric snapshots refreshed within the last 48 hours. Missing or stale metrics are not used for ranking or treated as zero. Buffer metrics are early and may lag or be unavailable; no website-conversion or guaranteed-growth claim is inferred. Unavailable review signals do not stop publishing.

Public review files contain coarse content themes and already-public example titles/links, never raw private metric values. Useful themes influence at most two of every five slots in newly prepared future plans; the remainder retain variety. Existing planned and queued posts are unchanged.

## Access and operation

BUFFER_API_KEY remains an encrypted GitHub Actions secret with only account:read, posts:read, posts:write and insights:read. publishing-access.json records expiry metadata only. The workflow warns during the final 30 days and refuses expired access. Renew before expiry; Buffer also sends expiry notices. No key value, private certificate, browser session or application source belongs in this repository.

Disable the Cloud video campaign workflow to pause creation. Review Buffer separately for posts already queued. Revoking the key ends the integration's access. Manual preflight validates content, channel identity and reconciliation without rendering or creating social posts. prepare prepares plans only; review performs the optional weekly content check. Smoke mode remains restricted to the already-authorized 7 November 2026 proof and should not be rerun.

Native failed-workflow notifications provide failure notices according to the account's settings. Disconnected channels, provider restrictions and credential renewal may require attention. No new paid service is authorized.

## Scheduler-delay recovery

The 08:00 SAST slot on 8 November 2026 was missed: GitHub had not delivered its preparation trigger. Earlier scheduled runs also arrived hours late. GitHub cron is best effort, so publication time must be held in Buffer ahead of time. The ahead preparer fills one future slot per trigger, always at least two hours before publication, with a 48-hour horizon and at most nine pending posts per channel. A durable daily ledger limits the campaign to three new render attempts per SAST day, including failed/uncertain attempts. Existing video reuse does not consume another render. No missed slot is backdated or flooded into the current queue.

Manual prime can prepare up to three future slots within the same daily budget and workflow deadline. Uncertain sends and unresolved renders stay recorded and are not retried blindly; another distinct safe slot can be prepared. Separate publication audits continue to report the missed 08:00 slot until it leaves their seven-day window. Ahead preparation does not turn that historical failure into a pass. Provider scheduling is still best effort, but prepared Buffer posts no longer depend on a trigger arriving just before publication.

### Media delivery repair — 8 November 2026
TikTok and Facebook rejected the release download URL at publication time while YouTube succeeded. A direct Buffer upload of the same validated 30fps H.264/AAC file recovered both existing posts. Scheduled campaign posts now use a redirect-free public-video-cache branch on raw.githubusercontent.com. Originals remain in GitHub Releases. The isolated cache contains only validated dated campaign MP4s, retains ten days plus upcoming videos, and replaces its own parentless cache snapshot to avoid accumulating MP4 Git history. It never writes application/source branches. No additional account, secret or subscription is required. `refresh-media` edits only future live scheduled posts and checks that IDs, captions, channel, status and publication times are preserved; it creates no posts or renders. The first native scheduled delivery using this route remains to be observed.

## Approved creative-v2 rollout — 12 November 2026

Newly prepared slots use the Owner-approved Heart female AI voice at0.97 speed, natural sentence pauses, six narration-timed scenes, original illustrative product photography, readable comparisons/checklists, light shopping humour and an actual website ending. Original shopping facts and arithmetic are preserved; examples remain explicitly illustrative. No music is introduced. The source lesson plans remain intact; creative narration is derived and recorded in each slot's creative-v2.json.

Authoring runs in the existing public GitHub Actions runner using the same open-source voice family as Reels and the reviewed renderer. This replaces the old repetitive Reels cards without changing the application or using a paid text/voice/video API. The three-new-slots-per-SAST-day budget remains enforced. Re-editing already-created scheduled slots creates no extra slots and does not call or bypass the public Reels job quota. Normal publishing times, channel checks, exact-post-ID reconciliation and no-duplicate guards remain.

`upgrade-creative` edits only exact live scheduled posts with at least20minutes lead, over the next48hours. IDs, dueAt and scheduled status must stay identical. Already published/sending/draft posts are never replaced. AI disclosures update alongside the media. Old MP4s remain in Releases; new `video-creative-v2.mp4` files and versioned public URLs prevent stale cached video delivery. Originals/provenance provide rollback evidence. The updater saves results after every channel change, and refuses uncertain render retries. Existing queued content is bound to its prior lesson facts.

## Retention-first mini-stories · active from 22 November 2026

Every new slot uses a short, varied shopping mini-story rather than the old repetitive
card format. It rotates the receipt, kitchen-courtroom and cupboard-POV visual
treatments, with fresh narration drawn from that slot's frozen lesson plan. Every video
ends with the CWUC call to action: “Visit CWhereUCheaper.co.za before your next checkout”
and the on-screen website URL. Captions retain the tracking URL and AI disclosure. The
campaign sends each reel through the existing Buffer route to all three channels.
Still-scheduled legacy posts in the next 48 hours are upgraded in place: their post IDs
and due times remain unchanged, while their media and captions become the mini-story version.

Compare watch time and early retention, where available, against recent comparable
posts on the same channel. Track each format separately. The automated weekly
review currently reads reach and view metrics, which cannot verify retention.

## Fresh mini-stories for new campaign reels

New scheduled videos and new sourced viewer responses use the mini-story renderer,
the approved Heart narration and the CWhereUCheaper ending. Open on the shopping
choice, then cut to different views of approved illustrative product art or a
matching graphic instead of holding the same image for the whole video. Sourced
price checks keep their evidence and distinguish illustrative visuals from prices.

The nine newly authored stories are keyed to vetted lessons. Later lessons keep
vetted facts and drop the shared stock hooks from the monthly plan. Before a new
slot is selected, compare its idea, opening line and non-CTA narration with the six
prior slots and the immediately following slot. Pick different opening art from
its approved options when the nearest neighbouring creative would repeat, or hold
the candidate. The asset library can be reused with spacing; this is not a claim
of never-reused footage or unlimited new ideas. A stale video cannot create a new
post via the old renderer. Existing scheduled IDs and times are not reset.

## creative-v5 refresh · Owner request 25 November 2026

New slots use `creative_v5.py`: full-bleed moving visuals, kinetic headlines, word-by-word
captions timed to the narration, animated price cards for the reveal beat, a CWUC bridge beat
showing the real homepage capture in a browser card, and a free-account end card with the URL and
"link in bio". Every story now follows hook → problem → reveal → CWUC bridge → free-account CTA.
Hooks speak to the viewer in under eight words. Bridge lines describe only free-site features
(same product across shops, basket comparison, watching a basket). Illustrative prices still say
"in this example" and the on-screen tag reads "Example prices · AI visuals". The spoken brand is
"See Where You Cheaper dot co dot za". Anton and Montserrat (SIL Open Font Licence, licences in
`creative-assets/fonts`) are bundled so the runner needs no font install. The giveaway end card
is unchanged. Narration may run up to 28 seconds.

### Live site footage in the bridge beat

`site_capture.py` records a real search on the public site before each v5 render: a headless
phone-sized browser types the slot's grocery search, submits it and scrolls the results. The
footage plays inside a phone frame during the CWUC beat, tagged "LIVE ON CWUC · <date>". The
prices are the site's own results with the site's own "checked" times on screen. Because the
narration says "across shops", the recorder only uses a search whose top six results show at
least two shops, trying the slot's search first and then `SITE_QUERY_ROTATION`. The mascot is
hidden during capture. Any failure (browser missing, site down, too few shops) falls back to the
homepage screenshot, so capture never blocks publishing. Set `CWUC_SITE_CAPTURE=0` to disable it.
The workflow installs Chromium in an optional step (`continue-on-error`).

## Numbers-first stories · creative-v6 · active from 1 December 2026

Owner request: the December plan titles matched none of the creative-v5 stories, so
every slot fell back to a lecture-style lesson (generic "LOOK CLOSER / CHECK THE
DETAILS" beats, a filler line and two back-to-back sales beats). A paid test showed
82% of viewers left within 2 seconds and 97% within 6.

From 1 December every regular slot uses `stories.py`: 32 illustrative price stories,
each with three hooks (numbers, twist, POV). Structure: big numbers hook on a photo,
two animated price tags (the choice), a comparison card with the CHEAPER stamp (the
reveal), one CWUC bridge with the live search, and a short free-account CTA, about 20
seconds. Rotation is deterministic per slot; no December video repeats and an opening
line returns only after about a month. All prices are invented examples: the video
carries EXAMPLE PRICES and captions say "Illustrative prices". Each slot records
`hook_style` for later review. The frozen monthly plans are unchanged and still decide
the slots; viewer-response and giveaway content keep their own scripts. The live
search capture now declines the analytics prompt so it does not cover the footage.
Queued posts within 48 hours are upgraded in place by the existing `upgrade-creative`
route, which every scheduled run calls.

## Deal alerts · creative-v7 · active from 1 December 2026

Owner feedback: lesson-style videos made viewers feel talked down to. Each regular
slot now first looks for a real deal on the public CWUC search (`deals.py`): the same
product (identical word set, at least four words) at two different shops, national
listings only, checked today or yesterday, with a gap of at least R5 and 5%. The video
shows the product, both shop prices, the gap and a live CWUC search of that product;
the caption gives both prices, both shops, the dates CWUC checked them and says prices
and stock change. Videos are prepared 2 to 48 hours ahead, so the caption's check
dates matter. If no qualifying pair is found, or the site cannot be read, the slot falls
back to the friendlier creative-v6 story bank. Live lookups run only inside the GitHub
Actions job. Every queued post is replaced in place through `upgrade-creative`; none
are deleted, so reconciliation guards stay intact. A slot whose earlier render failed
under a retired creative version, with no video and no posts, is re-rendered once.

## Real specials · active from 5 December 2026

Owner approval, 5 December 2026: when a slot finds no same-product pair at two shops, it
reads the published https://www.cwhereucheaper.co.za/real-deals table before falling back
to the story bank. The site lists only current prices genuinely below the item's usual
price (median over the 30 days before the drop, steady before, at least 5% and R10
lower); this job only reads that table (`deals.find_price_drop`). Captions give the
current and usual price, shop, drop date and check date, and say prices and stock change.
Narration uses the plain product name without model codes; names over 60 characters are
skipped and items are not repeated within a run. Any fetch or parse failure falls back to
the story bank.


## Buffer API economy and render retry (6 Dec 2026, owner approved)

- Preparation runs first check the GitHub slot ledgers. When every slot in the next 48 hours is already scheduled, or today's three renders are used, the run stops without calling Buffer. The three daily publication audits still check Buffer.
- Within one run, repeated Buffer reads reuse the first answer for up to 60 seconds; any Buffer change clears it.
- A local render cut off by the workflow limit (nothing sent, no external Reels job) gets one fresh attempt from a later run. A second failure stays held for review as before.
- A slot listed in `RETIRED_SLOTS` (or whose ledger has `retired`), owner approved, is skipped by the audit. 20261203-am was retired on 6 Dec 2026.

## TikTok search captions (owner approved 7 Dec 2026 22:51 SAST)

TikTok decides early whether to show a video beyond a small test audience, and much
discovery there is search. TikTok captions for deal and story slots now open with the
phrase people search for ("Cheapest Selati White Sugar 5kg in South Africa"), keep the
prices, check dates and AI disclosure, and end with 3-4 specific hashtags (brand, shop,
#SouthAfrica, #Specials). The website link is dropped on TikTok because it cannot be
tapped there; the caption says "link in bio" and ends with a short `(ref <slot>)` marker,
which `has_tag` reconciles exactly like `utm_content=<slot>`. Facebook and YouTube captions,
and giveaway posts on every channel, are unchanged. Real specials now say the product name
in the first spoken line. "Inspired posts" from TikTok Creator Search Insights can only be
made inside the TikTok app, not through Buffer.
