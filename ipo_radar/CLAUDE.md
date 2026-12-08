# ipo_radar/CLAUDE.md

DART filing parsers (`dart.py`): how the 증권발행실적보고서 and the 투자설명서 are read,
and why each rule exists. Loaded when working under `ipo_radar/`; the root CLAUDE.md
holds the constraints that apply everywhere (keychain key, 1s pace, tests first, diff
every deal before and after a parser change).

## 증권발행실적보고서 — how a filing is read

**How a filing is read.** Tables are read as tables, not as a stream of text: `<TR>`
rows and `<TD>`/`<TE>` cells with ROWSPAN and COLSPAN resolved into a grid (`_grid`).
A token-stream parser came first, and reading 230 of 255 deals was its ceiling. It
dropped empty cells, so continuation lines passed for rows, a missing 합계 merged two
brokerages, and `X | 1 | X` triples became one-application rows. Every rule below was
earned by a filing:
- **Columns are found by their header labels** (`_roles`), wherever they sit:
  - 청약단위, 청약건수, 청약수량;
  - the total, whose label names its own addends: `(D=B+C)`, `(E=B+C+D)` where 균등 is
    printed in two groups (데이원, 닷밀), `(F=C+E)` (엠앤씨 키움);
  - each addend by its letter, else the last column of its group. 큐리옥스's 비례 total
    is `최종비례배정수량(g=e+f)`.

  Whether an addend is 균등 or 비례 comes from the **group header** above it, not the
  leaf: 데이원 labels its 비례 column `균등배정수량(D)` under `비례방식`. Labels survive
  line breaks (`청약` / `건수`, 채비 KB), misspellings (`쳥악건수`, 비아이매트릭스) and a
  missing parenthesis (`균등배정수량C)`, 전진건설로봇).
- **A row is proven by its own arithmetic:** total = Σ addends, **exactly**. A unit can
  span several grid lines (닷밀 puts 313 비례 shares on a second line); spanned cells are
  one cell, so nothing counts twice. The main line alone is tried first (래블업's
  sub-lines split a 균등 total the main line already carries). A row that doesn't add up
  is dropped and counted (`rejected`), never guessed.
- **청약수량 is 단위 × 건수, by definition.** The printed figure is only classified:
  - `full`;
  - `half_net`: NH prints 단위 × 건수 ÷ 2 − 균등, the 증거금 basis left after 균등 (루미르,
    유진테크놀로지, 코스모 NH, LGCNS NH);
  - `typo`: 위너스 printed 50,472,000 for 42,000 × 10,187, exactly the gap to its
    summary.
- **Only the body counts.** A 정정 filing opens with 정정 전/후 copies of its tables
  before the `<COVER>`; 유라클 had three of everything.
- **A table can come in two halves.** 큐리옥스 prints 균등 in one table and 비례 plus the
  total in the next, with the same rows. A table with no total column is joined to the
  next one, row for row.
- **Brokerage headings.** A table's brokerage is the closest heading since the
  previous allocation table, caption tables included: `[삼성증권]`, then `(단위: 주)`,
  then the table (엠앤씨). Forms seen:
  - `[한국투자증권]`, which wins anywhere on a line (`※ …배정방식별 배정현황[KB증권]`,
    세나);
  - `1) 대신증권(주)- …`;
  - `2) (주)아이엠증권`.

  Prose notes like `주1) …(주)는` are skipped. Hangul spellings map to 38's Latin ones
  (케이비→KB, 엔에이치→NH, 디비→DB …). Only an unnamed lone table is assumed to be
  38's brokerage.
- **The filing must reconcile with itself** (`net_returns.reconcile`):
  - **Against the summary.** The tables' 청약수량 must come to 80–100.1% of the
    summary's in "3. 청약 및 배정현황". The summary's columns are found by label too.
    - Under 100%: a table left unread, which costs only its own rows.
    - Over: rows that shouldn't exist.
    - The filer's own 합계 may count NH at its half-net figure (LGCNS: exact that way),
      so either total may match.
  - **Allotted shares** may fall short of 최종배정, because 잔여주 and 실권주 go to the
    인수인, but must never exceed it.
  - **The summary's 금액 is a second witness** (`summary_qty`), priced at the full or
    the 50% 증거금 price:
    - 바이오비쥬: printed 884,413,080, 금액 = 884,143,080 × 9,100 ÷ 2, which is what its
      tables add up to;
    - 이지스: the whole row shifted one cell.
  - **A summary whose 청약 equals its 배정 is a copied column** (신성에스티, 필에너지,
    엑셀세라퓨틱스). So is a 금액 computed from it. Those deals are checked by 청약건수
    instead, plus 38's ratio within 15%.
- **The 청약한도 comes from the 투자설명서, not from 38** (`parse_limits`,
  `prospectus_limit`; `limit_source` `prospectus`). The backtest uses each
  brokerage's 100% tier, at the brokerage offering the most. See the 투자설명서 section for what 38
  got wrong.
- **Which row.** The exact 청약 amount at that limit; 252 of 255 deals have one.
  Where 38's figure is the fallback (no 투자설명서 read), its high end first, then
  its low end: 38's high end assumes a 20% upsizing that usually didn't happen.
- **Otherwise, interpolate** (`dart_interp`) between the rows either side, and only
  when both give the same 비례 rate per share. Nobody applied at exactly that
  amount: 인제니아 (undersubscribed 3:1, a flat 0.2635 비례 per share across the
  whole ladder), 케이뱅크 and 에코프로머티리얼즈 (large KOSPI limits).
  - Leave-one-out over 236 exact deals: median error 1.5%, within 1% on every allocation of 50 shares or more
    (about a share at most there).
  - One neighbour is never enough: a nearby unit once read 44주 for a 420,000주
    "limit" that was 38's share count.

Expected shares per application are the row's 균등 and 비례 totals ÷ 청약건수. That's
exact in expectation, lottery top-ups included.

**Why 38 and the filing disagree.** It's a difference in source, not a parse error. 23
deals differ by more than 2%, and the filing is used for all of them:
- **Announced vs final.** 38 reports the ratio announced at close; the filing reports
  the final one, after 중복·부적격 청약 were voided. Both are public: for 빅웨이브로보틱스
  dealsite reported 1375.34 (= 38), and alphasquare 1307.78 from 248,338건 (= filing).
- **KOSPI denominator.** On (유가) listings 38's ratio is exactly ×0.833 the filing's
  (티엠씨 1305.46 / 1566.56, 명인제약, 대한조선, 더본코리아, 산일전기 …). 38 divides by a
  retail pool at 30% of the offering where the actual allotment was 25%.
- **38 errors.** 로킷헬스케어: 38 80.44, filing 40.15; press reported "80 대 1" alongside
  SK 33.81 and KB 97.67. It looks like 38 published the 비례 ratio in its 통합 field.
- **Ratio comparisons use the 일반 allotment as the denominator.** The tables' own
  totals leave out 잔여주 and 실권주, which once made 아이씨티케이 read 1899.67 against a
  reported 1,107.95.

Coverage at 2026-11-12: all 255 deals, 252 exact and 3 interpolated. The two REITs stay
skipped: their filings carry no allocation table. A new layout gets a test in
`tests/test_dart.py` first, and it must leave reconciliation passing. Changing the
parser means diffing every deal's allocation before and after; only the deals you
meant to move should move.

## 투자설명서 — the 청약한도 each brokerage actually offered

`parse_limits()` reads a deal's final 투자설명서 (`kind=dart.PROSPECTUS`, the newest
non-예비 one filed in the 60 days before the 청약). It parses the '일반청약자
배정물량, 최고청약한도' table and the notes after it, and returns each brokerage's
tiers and its 100% base. 38 copies these figures by hand, and the audit found that
it is not one tier:

| 38's figure vs the 100% tier | deals |
|---|---|
| its low end (38's high end is an upsizing that did not happen) | 207 |
| half of it (38 shows the 50% tier: 한투, 삼성, IBK) | 19 |
| double or triple (38 shows 200%/300%: 대신, 신영) | 5 |
| another figure or another brokerage | 19 |

Among the last group:
- **필에너지:** 미래 was shown 삼성's 5,000~6,000; it was 29,500.
- **케이엔알:** DB was shown NH's 150% tier; DB was 26,300 for everyone.
- **LS머트리얼즈:** 키움 6,000~7,000 against a real 100,000, where the filing has 7,586
  applications.
- **엠디바이스:** 18,900 was not even a valid amount (1,000주 steps).
- **동인기연:** 38 kept the pre-정정 15,000~18,000; it was 12,000.

Wordings, each from a filing (one test per form in `tests/test_dart.py`):
- `25,000주 (100%)`, `18,000 주 (온라인, 100%)`: 대신, 미래, NH, 한투, 유안타;
- tier tables, `일반 청약자격 | 100% | 15,000주`: 삼성;
- `청약한도의 100%인 8,000주~10,000주`: 한투 (에스에프씨, a live filing; `배정물량의 25%인` is
  not a tier, so the pattern is anchored on 청약한도);
- `일반(100%)그룹의 청약한도: 7,000주`, `일반고객(100%)의 청약한도 : 15,000주`: 신영, IBK;
- no percentage, `일반고객의 청약한도 : 10,000주` or `일반청약자 최고청약한도는 20,000주
  이나`: 하나, BNK;
- one limit for everyone, only the table's figure: DB, 하이, 키움, BNK.

Rules that came from failures:
- **The table's own figure is not the base when tiers are listed.** NH prints its 300%
  there, and 신영 its 300%.
- **Inline tags split numbers** (`15, 0 00주 (10 0%)`, 에스오에스랩), so spaces inside
  digits are removed. The window is matched as one string, and a tier belongs to the
  brokerage named last before it.
- **A row labelled `일반청약자`** takes its brokerage from the caption above (로킷 SK).
- **A missing 100% line is derived** from another tier (200% halved), labelled
  `prospectus_derived`. No deal needs it today.
- **The best brokerage is chosen only when every brokerage was read.** Otherwise
  only 38's own is trusted, since the unread one may be the best.
- **Ranged limits.** 27 final prospectuses keep a pre-pricing range. The filing's rows
  decide which end applied: applicants pile up at each tier's maximum, so the end
  with more applications across its tier amounts wins.
  - 씨케이솔루션: 12,355 / 1,994 / 1,695 at the high end's 100/150/200% amounts,
    against 1,055 / 144 / 53 at the low end's.
  - 두산로보틱스: 559 at the high end's 162,000 against 11 at 136,000.

  Five deals take the high end: 씨케이, 두산, 더본코리아, 산일전기, 달바글로벌.
  Their summed allotments point to the low end, so the rows are what decides
  there; why the brokerages ran the higher limits isn't explained in either
  filing.
  - With no rows at either end, the 일반 allotment against the summed brokerage
    allotments decides.

Checks on the result (2026-11-12):
- **Independent anchors:** the six limits verified earlier on the brokerages' own
  pages (동원파츠, 래블업, 인텔리빅스, 바로팜, 티앤이코리아, 멜콘) all match exactly.
- **Top tier mistaken for the base:** checked by looking for a filing whose largest
  amount equals the base at a brokerage that has tiers. One case: 비아이매트릭스 IBK.
  Its prospectus states 100% = 30,000 and 200% = 60,000, yet nobody applied above
  30,000. It is unresolved; the prospectus figure is kept.
- **Only the base read:** where higher tiers went unread (하나, 키움), the filing's
  largest amount is a clean 1.5×, 2× or 3× of the base, as it should be.

The rows themselves are the main check: 252 of 255 deals have a row
at the chosen amount, often among the busiest. 케이엔알 26,300 had 18,333 applications,
and 시큐레터 16,000 had 21,077. The largest amount is usually the top tier at that base
(현대힘스 216,000 = 2 × 108,000).

## 수요예측 결과 — the post-pricing filing (`parse_pricing`)

Read live, as a backfill for a deal 38 hasn't posted (root CLAUDE.md). The filing is the
`[기재정정]투자설명서` or `[발행조건확정]증권신고서` filed when pricing closes:
- **확정공모가:** `주당 확정공모가액 | 8,000원`, or the sentence `확정공모가액을
  8,000원으로 … 결정`.
- **기관경쟁률:** the `경쟁률` row of `(가) 수요예측 참여 내역`, last figure (the 합계).
  The label can carry a footnote (`경쟁률주2)`) and the value a suffix (`1819.7 :1`).
- **확약:** `(다) 의무보유확약기간별 수요예측 참여내역`, by quantity:
  (합계 − 미확약) / 합계, which is 38's own definition.

Rules from the cached filings, each with a test in `tests/test_dart.py`:
- **The 합계 group must be overall:** every header cell above it must read 합계. A
  합계 under `외국 기관투자자` is that half's subtotal (씨케이솔루션). With no overall
  column anywhere, the per-type 수량 columns of every table in the run are summed.
- **Domestic and foreign are often two tables,** the 합계 in the second (그린광학,
  비츠로넥스텍), with a one-cell `(단위: 건, 주, 원)` caption between them that doesn't
  end the run.
- **The quantity column is the one with the largest values,** not the one labelled 수량:
  노브랜드 headed its 건수/수량 pair `수량 | 비중`.
- **The denominator is the total row** (`합계`, `계`, `총 합계`). 필에너지 left `-` in
  two of its 합계 cells, and 큐리옥스's 합계 column has its tenor rows out of order.
- **Older labels:** the corner reads `확약기간` and the rows `6개월` / `2주` (싸이닉솔루션).
- **Partial results count as none.** Five 투자설명서 carry the price without the tables
  (동원파츠, 티앤이코리아, 비아이매트릭스, 컨텍, 더핑크퐁컴퍼니), which is why the 증권신고서
  is read next.

Checked against 38 over the 232 cached post-pricing 투자설명서 (2026-12-08): 227 read
in full, and 218 agree with 38 on all three figures. Of the other nine:
- **38 is wrong:**
  - 알지노믹스 1871.43 (the filing prints 848.91);
  - 케이엔알시스템 31.86% (double: 38 counted the 소계 row as well);
  - 온코크로스 and 에이치브이엠 0% (38's own tenor breakdown isn't zero).
- **Rounding:** 에이텀 136.4 vs 136.45.
- **Unexplained, the filing's tables giving the parser's figure:** 나라스페이스 5.53 vs
  5.63, 피스피스 5.68 vs 5.84, 삼양엔씨켐 1.44 vs 1.14, 큐리오시스 55.67 vs 67.57.

38 and the filing agreed exactly on the one live deal read so far (인터엑스, 83.81 /
0.08% / 8,000).

**`lockup_breakdown.total` is the 확약 total** (the sum of the tenors), which is what
`score.long_tenor_share` divides by. That holds for both sources: `parse._lockup_breakdown`
corrects 38's `합계` where it's the whole book (root CLAUDE.md). With that fix, the
3개월+ share from the filing and from 38 agree on 217 of 220 deals. Before it, they
agreed on 164 of 216. Of the three left, 케이엔알시스템 is the doubled-합계 38 error.
