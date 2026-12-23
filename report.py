import json, re, duckdb, pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph as P, Table, PageBreak, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
D='/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('R',D+'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('B',D+'DejaVuSans-Bold.ttf'))
pdfmetrics.registerFontFamily('R',normal='R',bold='B')
body=ParagraphStyle('b',fontName='R',fontSize=9,leading=12.5,spaceAfter=5); h=ParagraphStyle('h',parent=body,fontName='B',fontSize=12,leading=16,spaceBefore=6)
small=ParagraphStyle('s',parent=body,fontSize=7.2,leading=9,spaceAfter=0); S=[]
H=lambda t:S.append(P(t,h)); T=lambda t:S.append(P(t,body)); L=lambda xs:[S.append(P('• '+x,body)) for x in xs]
def tab(rows,w=None):
    S.append(Table([[P(str(c),small) for c in r] for r in rows],colWidths=w,repeatRows=1,style=[('GRID',(0,0),(-1,-1),.4,colors.lightgrey),
      ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8f5')),('VALIGN',(0,0),(-1,-1),'TOP')])); S.append(Spacer(1,6))
R=json.load(open('data/results.json')); con=duckdb.connect(); con.execute(open('sql/01_clean.sql').read()); q=lambda s:con.execute(s).df()
night=q("select city,sum(net_revenue-rider_cost-7) v,sum(refund) r,experiment_group g,count(*) n from fact where since_launch and is_night group by city,g")
users=pd.read_csv('data/experiment_assignment.csv').experiment_group.value_counts(); scale=users.sum()/users['control']
refadj={x.city:x.r*scale for x in night[night.g=='control'].itertuples()}
C={r['city']:r for r in R['city']}; lk=lambda v:f"{v/1e5:+.2f}"

H('CFO memo: Night Owl (midnight to 4 AM), 28 Sep to 22 Nov 2026')
T('<b>Decision: keep night delivery, but not in its current form.</b> (1) End free night delivery now and charge ₹25. (2) Keep nights in Bengaluru and Mumbai. '
  '(3) In Gurugram and Hyderabad, run 4 weeks with 2 night stores instead of 4; close nights there if stores do not reach about 38 orders per store-night.')
H('Evidence')
L(['<b>Nights lose money today.</b> Margin is −₹21.52 per night order against +₹97.17 by day, about ₹6.3 lakh lost in 8 weeks. Before store cost a night order earns ₹48.71: the gap is ₹2,300 per store-night spread over too few orders.',
 '<b>The loss is concentrated.</b> Gurugram (−₹2.65 lakh) and Hyderabad (−₹2.64 lakh) are 84% of it. Their stores average 23 night orders; break-even with the fee is 36 to 38. Bengaluru averages 45, Mumbai 40.',
 '<b>Free delivery does not buy a lasting habit.</b> Its lift in night orders fell from 37% in week 1 to 0% in week 8 (95% CI −7% to +7%). It turns −₹8 per night order into −₹33, and all-hours variable margin per user was 2.0% lower (CI 0.3% to 3.7%). It did not add day orders (+1.0%, CI −0.8% to +2.7%).'])
H('What to expect (₹ lakh per 8 weeks, demand as in the paying control group)')
tab([['City','As run','Fee for all, 4 stores','Fee for all, refunds also deducted']]+[[c,lk(v['as_run']),lk(v['fee_for_all']),lk(v['fee_for_all']-refadj[c])] for c,v in C.items()])
keep=lambda c:(515200/2)/(515200+C[c]['fee_for_all'])*100
T(f"Halving stores in Gurugram and Hyderabad breaks even only if they keep at least {keep('Gurugram'):.0f}% and {keep('Hyderabad'):.0f}% of demand. That is untested, which is why it is a trial.")
H('Risks')
L(['<b>Refunds.</b> The cost sheet margin leaves them out. Deducting them in full takes nights to −₹34.44 per order, and Bengaluru and Mumbai would lose money even with the fee. Fix night refunds (2.7% of GMV vs 1.8%) and review these two cities after 4 weeks.',
 '<b>Forecast of behaviour.</b> "Fee for all" assumes everyone behaves like the control group; removing a free benefit may hurt more than never offering it.',
 '<b>Assumptions.</b> Store-night cost is avoidable when a store closes; fewer stores may slow delivery. Only 8 weeks of data, so long-term retention value is unmeasured.'])
S.append(PageBreak())

H('1. Data quality')
tab([['Issue','Rows affected','Fix','Rows after'],['Raw file','340,249','','340,249'],
 ['Duplicate order_id (copies differ only in city spelling / time format)','3,702 extra (3,477 delivered, 102 cancelled, 123 refund)','Keep one per order_id','336,547'],
 ['Test orders (is_test, C_TEST_QA, ₹1 GMV)','917 raw, 900 left after de-duplication','Drop','335,647'],
 ['City spellings (Bombay, BLR, Gurgaon, Hyd, case, spaces)','102,359 raw','Map to 4 cities','335,647'],
 ['legacy_pos stamped in UTC, app in IST','102,224 raw; 17,710 change night/day flag, 10,423 change date','Add 5h30m to legacy_pos','335,647'],
 ['Refunds as negative rows, stamped 6h after the order','10,005','Join to the original order; use its time','325,642 orders'],
 ['Cancelled orders','8,661','Exclude','316,981 delivered']],[150,120,150,95])
T('Checks: duplicate pairs match exactly once 5h30m is added, and no order falls between 00:00 and 04:00 before launch (refund rows aside).')
H('2. Unit economics since launch (₹ per delivered order)')
tab([['','GMV','Discount','Net revenue','Rider','Packaging','Night store','Margin'],['Day','575.30','11.73','138.99','34.81','7.00','0.00','97.17'],['Night','475.08','10.84','113.71','58.00','7.00','70.23','−21.52']])
p=q("select city,case when hr<4 then '00-04' when hr<8 then '04-08' when hr<12 then '08-12' when hr<16 then '12-16' when hr<20 then '16-20' else '20-24' end b,avg(cm) v from fact where since_launch group by all").pivot(index='b',columns='city',values='v')
tab([['Hour band']+list(p.columns)]+[[i]+[f'{v:,.2f}' for v in r] for i,r in p.iterrows()])
T('Night orders are not margin-positive in any city: Bengaluru −1.77, Mumbai −9.41, Gurugram −50.65, Hyderabad −52.14. Net revenue = 22% × (GMV − discount) + delivery fee. Store cost covers 16 night stores × 56 nights × ₹2,300 = ₹20.6 lakh, including idle store-nights.')
S.append(PageBreak())

H('3. The 12 questions')
ans=['316,981','Bengaluru ₹3,21,23,772; Mumbai ₹2,91,64,027; Gurugram ₹1,70,17,373; Hyderabad ₹1,68,15,853','16.89%','Night ₹475.08; day ₹575.30','Night 80.31%; day 66.58%','Night −₹21.52; day ₹97.17','Hyderabad (−₹52.14)','85.72% (of 8,968 night customers)','Night 2.72%; day 1.81%','3,702','102,224','Free 0.7467; control 0.6501; lift +14.85%']
blocks=[b.split('\n',1) for b in re.split(r'(?m)^(?=-- Q\d)',open('sql/02_questions.sql').read()) if b.strip()]
tab([['Question','Answer','Query (tables built by sql/01_clean.sql)']]+[[t[3:],a,sql.strip().replace('<','&lt;')] for (t,sql),a in zip(blocks,ans)],[95,110,310])
S.append(PageBreak())

H('4. Experiment: free night delivery vs control')
T(f"<b>Randomisation.</b> 21,098 free vs 20,902 control (sample-ratio p = {R['srm_p']:.2f}); city mix balanced (p = {R['city_p']:.2f}); pre-launch orders and GMV balanced. "
  f"Two small imbalances: share with any pre-launch order (86.8% vs 85.8%, p = 0.002) and days since signup (254 vs 257, p = 0.009). Adjusting for them leaves the frequency lift at {R['adj_lift']:.1f}%.")
tab([['Metric','Control','Free','Difference (95% CI)','p']]+[[e['metric'],f"{e['control']:.4g}",f"{e['free']:.4g}",f"{e['diff']:+.4g} ({e['ci_low']:+.4g} to {e['ci_high']:+.4g})",'&lt;0.001' if e['p']<.001 else f"{e['p']:.3f}"] for e in R['effects']],[190,55,55,160,45])
T('Users are the unit; all assigned users are counted. AOV uses user-clustered errors. Several metrics are tested without a multiplicity correction.')
tab([['Week']+[str(i) for i in range(1,9)],['Lift %']+[f"{w['lift_pct']:.0f}" for w in R['weekly']]])
T(f"<b>Novelty.</b> The free-minus-control change from weeks 1-4 to weeks 5-8 is {R['novelty']['diff']:+.3f} orders per user (p &lt; 0.001). The 8-week average overstates the lasting effect.")
T('<b>How this could be wrong.</b> Both groups share stores and riders, so one can affect the other; week 8 alone is noisy; seasonality is shared by both groups but its interaction with free delivery is not measured.')
H('5. Bonus')
d=R['did']
T(f"<b>Day habit.</b> From before to after launch, night adopters' day orders per week changed by {d['adopters']:+.4f} and others' by {d['others']:+.4f}: difference {d['did']:+.4f} (95% CI {d['did']-1.96*d['se']:+.4f} to {d['did']+1.96*d['se']:+.4f}). No evidence of more day ordering. Adopters are self-selected, so the experiment result above is the stronger test.")
T(f"<b>Night forecast.</b> About {R['fc_weeks'][0]:,.0f} orders per week for the next 4 weeks (same-weekday average of the last 28 days). Backtest error on the last 14 days: {R['mape']:.1f}%, against {R['mape_trend']:.1f}% for a trend model, which was rejected. It assumes the current offer and no holiday effect; ending free delivery would change demand.")
H('6. AI judgment')
T('<b>Where AI helped.</b> Claude (an AI model) wrote the cleaning SQL, the analysis code, the dashboard and the first draft of this report.')
T('<b>How it was checked.</b> Duplicate pairs confirmed the UTC offset; pre-launch night orders are zero after conversion; dashboard night figures match the SQL (29,343 orders, −₹21.52); the lift was re-estimated with covariate adjustment.')
T('<b>Where it was wrong.</b> An early check used refund rows\' own timestamps and showed 1,267 "night orders" at stores with no night service. Refunds are stamped 6 hours after the order; using the original order time, the count is zero. Its first forecast (trend plus weekday) also did worse than a simple average and was replaced.')
SimpleDocTemplate('docs/report.pdf',pagesize=A4,leftMargin=40,rightMargin=40,topMargin=36,bottomMargin=36).build(S)
print({c:round((v['fee_for_all']-refadj[c])/1e5,2) for c,v in C.items()})
