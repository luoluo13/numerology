import unittest
from datetime import datetime, timedelta
from app.knowledge import library
from app.core import bazi, calendar as cal, daliuren as lr, qimen as qm, liuyao as ly, meihua as mh, xingming as xm, hepan, ziwei as zw
from app.core.ziwei.chart import build_chart
from app.core.ziwei.patterns import detect


def birth(time, **kwargs):
    return bazi.calculate(dict(birth_datetime=time, gender='男', **kwargs))


def chart(time, year=2032):
    return build_chart('', '男', datetime.fromisoformat(time), year)


def patterns(time):
    return {p['name']: p for p in detect(chart(time))}


class Revisions(unittest.TestCase):

    def test_month_scope(self):
        for stem in cal.STEMS:
            for month in library._MONTH_NAMES:
                doc = library.qiongtong_lookup(stem, month)
                self.assertTrue(doc['passages'], (stem, month))
                self.assertTrue(all(p['text'] in doc['paragraphs'] for p in doc['passages']))
        self.assertEqual(birth('2024-07-09 12:00')['favorable']['tiaohou_stems'],list('丁庚'))
        self.assertEqual(birth('2024-09-10 12:00')['favorable']['tiaohou_stems'],list('甲丙庚'))
        for m, yes, no in [('八月',472,473),('九月',473,472)]:
            d=library.qiongtong_lookup('丁',m)
            self.assertIn(yes,d['lines'])
            self.assertNotIn(no,d['lines'])
        self.assertIn(1003,library.qiongtong_lookup('辛','七月')['lines'])

    def test_month_rules(self):
        from app.core.tiaohou import select
        def rule(s,m,**kw):
            return ''.join(select(library.qiongtong_lookup(s,m+'月'),**kw)[0])
        for s in cal.STEMS:
            for m in library._MONTH_NAMES:
                doc=library.qiongtong_lookup(s,m)
                stems, roles=select(doc)
                self.assertTrue(roles,(s,m))
                self.assertTrue(all(r['line'] in doc['lines'] for r in roles))
        for s,m,out in [('戊','九','甲癸'),('庚','四','壬戊丙'),('辛','七','壬'),('丙','六','壬庚')]:
            self.assertEqual(rule(s,m),out)
        self.assertEqual(rule('戊','九',visible='辛'),'癸丙')
        for s,m,t,a,b in [('乙','八','秋分','癸','丙癸'),('癸','三','谷雨','丙','丙辛甲')]:
            dt=cal.get_solar_term(2024,t)
            self.assertEqual(rule(s,m,dt=dt-timedelta(seconds=1)),a)
            self.assertEqual(rule(s,m,dt=dt),b)

    def test_use(self):
        for line in """2012-02-23 12:00 火
        1918-01-20 12:00 金
        2056-11-29 12:00 火
        1951-08-31 20:00 金
        1951-08-31 04:00 金
        1904-03-31 08:00 火
        1992-07-30 06:00 金
        1949-08-04 02:00 木
        1908-07-30 02:00 火
        2000-04-04 00:00 木
        1945-03-05 02:00 木
        1999-07-01 06:00 火
        1936-08-02 14:00 土
        2005-06-03 08:00 金
        2017-05-31 08:00 金
        1982-09-04 20:00 火
        1995-05-05 08:00 木
        1924-02-29 14:00 火
        1956-11-09 04:00 火
        1935-03-01 12:00 土
        2001-02-22 02:00 木
        1988-12-23 22:00 木
        1984-03-21 12:00 火
        1941-08-22 20:00 金
        1987-02-23 08:00 火
        1971-02-20 14:00 木
        2008-08-30 02:00 木
        1903-03-27 14:00 水
        2011-01-21 14:00 木
        2072-04-24 20:00 土
        1935-04-30 04:00 木
        2061-01-21 16:00 水
        2069-12-27 08:00 水
        2008-01-01 10:00 土
        1948-11-01 14:00 水
        1948-07-25 00:00 木""".splitlines():
            date, time, expected=line.split()
            f=birth(date+" "+time)["favorable"]
            self.assertIn(expected,f['primary'],line)
            self.assertNotIn(expected,f['avoid'])
        d=birth('1933-12-23 18:00')
        a,b=d['luck']['cycles'][:2]
        self.assertEqual((a['gz'],a['favorable'],b['gz'],b['favorable']),('癸亥',True,'壬戌',False))
        self.assertIn('金',birth('1971-02-20 14:00')['favorable']['avoid'])
        self.assertEqual(birth('2008-01-01 10:00')['favorable']['primary'],['土'])

    def test_cycle_support(self):
        def cycle(date):
            return bazi.calculate(dict(birth_datetime=date, gender="女",
                                       as_of="2024-08-01 09:00"))["luck"]["current_cycle"]

        secondary = cycle("1990-03-13 10:00")
        self.assertTrue(secondary["branch_support"])
        self.assertTrue(secondary["favorable"])
        neutral = cycle("1990-01-29 10:00")
        self.assertIsNone(neutral["favorable"])
        self.assertNotIn("相违", neutral["support_label"])
        for stem, branch in (("金", "火"), ("火", "金")):
            mixed = bazi.luck_support(stem, branch, ["金"], ["火"])
            self.assertEqual(mixed["support_label"], "喜忌并见")
            self.assertIsNone(mixed["favorable"])

    def test_hepan_mixed_cycle(self):
        from app.core.hepan import fortune

        # 甲辰年干木支土，不在双方喜忌中。壬午运一喜一忌。
        person = dict(name="甲", current_year={"year": 2024},
                      favorable={"elements": ["水"], "avoid": ["火"]})
        other = dict(name="乙", current_year={"year": 2024},
                     favorable={"elements": ["金"], "avoid": ["火"]})
        cycle = dict(stem_element="水", branch_element="火", gz="壬午",
                     **bazi.luck_support("水", "火", ["水"], ["火"]))
        report = fortune.analyze(dict(person, current_cycle=cycle), other)
        self.assertIn("喜忌并见", report["summary"])
        self.assertEqual(report["score"], fortune.analyze(person, other)["score"])
        self.assertIsNone(report["a_years"][0]["favorable"])

    def test_solar_term_boundary(self):
        spring = cal.lichun(2024)
        self.assertEqual(spring, datetime(2024, 2, 4, 16, 27, 8))
        for dt, year, month in [(spring - timedelta(seconds=1), "癸卯", "乙丑"),
                                (spring, "甲辰", "丙寅")]:
            fp = cal.get_four_pillars(dt)
            self.assertEqual((fp["year"]["gz"], fp["month"]["gz"]), (year, month))

    def test_start(self):
        def run(when):
            return birth('1990-01-03 12:00',as_of=when)['luck']
        d=run('1998-06-01')
        self.assertIsNone(d['current_cycle'])
        for i in (0,1):
            dt=datetime.fromisoformat(d['cycles'][i]['start_at'])
            self.assertEqual((run(str(dt-timedelta(seconds=1)))['current_cycle'] or {}).get('index',0),i)
            self.assertEqual(run(str(dt))['current_cycle']['index'],i+1)
        self.assertEqual(run('1999-02-02')['current_cycle'],run('1999-02-06')['current_cycle'])
        from app.core.hepan.base import prepare_person
        self.assertIsNone(prepare_person(dict(birth_datetime='1990-01-03 12:00',as_of='1998-06-01'),'甲')['current_cycle'])

    def test_depth(self):
        for top,bottom,direction,n in [('午','申','上克下',2),('戌','子','上克下',1),('戌','寅','下贼上',2),('子','辰','下贼上',4)]:
            self.assertEqual(lr._shehai_depth(top,bottom,direction),n)
        r=lr.calculate(dict(datetime='2024-01-13 16:00',month_general='卯'))
        self.assertEqual(''.join(t['branch'] for t in r['chuan']),'子未寅')

    def test_triple(self):
        def names(m):
            r=lr.calculate(dict(datetime='2024-01-25 12:00',month_general=m))
            return {x['name'] for x in r['extra_keti']}
        self.assertIn("三交",names("酉"))
        self.assertNotIn("九丑",names("酉"))
        self.assertIn("九丑",names("未"))
        self.assertNotIn("三交",names("未"))

    def test_wander(self):
        positions=set()
        for i in range(60):
            for m in cal.BRANCHES:
                r=lr.calculate(dict(datetime=(datetime(2024,1,1)+timedelta(days=i)).isoformat(),month_general=m))
                c=[p['branch'] for p in r['chuan']]
                names={x['name'] for x in r['extra_keti']}
                self.assertEqual('六仪' in names,r['xun']['head_branch'] in c)
                if '六仪' in names:positions.add(c.index(r['xun']['head_branch']))
                self.assertEqual('游子' in names,set(c)<=set('辰戌丑未'))
        self.assertEqual(positions,{0,1,2})

    def test_stars(self):
        from app.core.qimen import constants as c, patterns as q
        for star in ('天蓬','天芮','天柱','天英','天冲','天任','天辅'):
            v=lambda s:q._star_score(c.STAR_LUCK[star],s)
            self.assertGreater(min(map(v,'旺相')),max(map(v,'休囚废')))
            if c.STAR_LUCK[star].endswith('吉'):self.assertEqual(v('休'),0)

    def test_returning(self):
        from app.core.qimen import chart,patterns as q
        for hour in range(0,24,2):
            c=chart.build_chart(datetime(2024,1,12,hour),'')
            a=q.analyze(c)
            if hour==18:
                p=c['palaces'][2]
                k=next(k for k in p['keying'] if k['tian_gan']=='戊')
                self.assertEqual(k['kind'],'凶')
                self.assertIn('寄',k['origin'])
                self.assertNotIn('青龙返首',p['pattern_names'])
                self.assertLessEqual(p['score'],0)
        self.assertFalse(q._breaks('戊',2,'生门'))
        self.assertIn('击刑',q._breaks('己',2,'生门'))
        self.assertEqual(len(q.SHI_GAN)+len(q.SAN_QI_GONG),105)

    def test_changing(self):
        from itertools import product
        for nums in product((6,7,8,9),repeat=6):
            r=ly.calculate(dict(date='2024-03-01',question='出行',sums=list(nums)))
            for line in r['ben']['lines']:
                if line['moving'] and not line['is_shi']:
                    self.assertEqual(line['direct_change_score'],0)
            if nums==(6,7,7,8,7,7):
                self.assertEqual(r['fortune'],'平')

    def test_target(self):
        for s in ['777779','779777','777777','779779']:
            r=ly.calculate(dict(sums=list(map(int,s)),question='父母',date='2024-03-01'))
            y=r['yong_shen']
            self.assertIn(y['line']['position'],y['positions'])
            if s.count('9')==1:self.assertEqual(y['line']['position'],s.index('9')+1)
            note=r['sections'][2]['content']
            self.assertFalse('用神持世' in note and '用神临应' in note)
        from itertools import product
        fs=[ly.calculate(dict(date='2024-03-01',sums=list(s),question='财'))['yong_shen']['fushen'] for s in product([7,8],repeat=6)]
        self.assertGreater(len({f['relation'] for f in fs if f}),1)

    def test_calendar_lines(self):
        def ask(q,d=1):
            return ly.calculate(dict(date=(datetime(2024,3,1)+timedelta(days=d-1)).isoformat(),question=q,sums=[7]*6))
        for q,w in [('父母疾病','父母'),('兄弟平安','兄弟'),('子女病','子孙'),('我的健康','世爻')]:
            self.assertEqual(ask(q)['yong_shen']['liuqin'],w)
        rs=[ask('父母',n) for n in range(1,62)]
        flags={s for r in rs for l in r['ben']['lines'] for s in l['calendar_notes']}
        self.assertTrue(set(('日合','暗动','日破','月破','旬空'))<=flags)
        self.assertGreater(len({r['fortune_score'] for r in rs}),1)

    def test_balance(self):
        def ask(ns,q='寺院牌额'):
            return mh.calculate(dict(numbers=ns,question=q))
        self.assertEqual(ask([7,8])['fortune'],'偏凶')
        self.assertIn(ask([7,10])['fortune'],('吉','大吉'))
        self.assertNotEqual(ask([7,8],'合作')['fortune'],ask([7,8])['fortune'])
        for t,word in [('2025-01-16 16:00','有伤有救'),('2025-04-13 06:00','重克')]:
            r=mh.calculate(dict(method='time',datetime=t))
            self.assertIn(word,r['judgment'])
            self.assertEqual(len(r['relations']['hu']['sides']),2)

    def test_strokes(self):
        for char, n in zip('凌莫涂漆郝波王郎陈华',[10,13,11,15,14,9,4,9,16,14]):
            r=xm.calculate({'name':char+'明'})
            self.assertEqual(r['strokes'][0]['strokes'],n)
            self.assertEqual([r['grids'][k]['number'] for k in ['天格','人格','地格','外格','总格']],[n+1,n+8,9,2,n+8])

    def test_motion(self):
        for values in "678789 688798 688998 689668 689797 689799 689868 768678 768876 768878 776797 776799 778797 778799 787876 787978 868686 869677 869697 869877 878789 878876 887668 887797 887799 887868 888686 888798 888998 898677 898789 898877 976797 976799 888686 888888".split():
            r=ly.calculate(dict(date='2020-01-01' if values=='888686' else '2024-03-01',question='父母',sums=list(map(int,values))))
            note=r['sections'][2]['content']
            if values=='888888':self.assertIn('无明动',note)
            else:self.assertIn('发动',note)

    def test_ci(self):
        from app.core.engine import result_context
        checks={'坤为地':'东北丧朋','山水蒙':'渎则不告','山泽损':'二簋','泽天夬':'告自邑','雷山小过':'飞鸟遗之音'}
        for i in range(1,9):
            for j in range(1,9):
                r=mh.calculate({'numbers':[i,j]})
                b=r['ben']
                self.assertIn(checks.get(b['name'],''),b['gua_ci'])
                for k in ['meaning','gua_ci']:self.assertIn(b[k],result_context(r))
                self.assertEqual((b['level'],b['text_score']),mh._judge_level(b['gua_ci']))

    def test_topic(self):
        for q in ('官司','打官司','诉讼','官非','工作合同官司','事业','官运'):
            expected='事业官禄' if q in ('事业','官运') else '词讼官非'
            for calc in [lr.calculate,qm.calculate]:
                y=calc(dict(datetime='2024-03-01 12:00',question=q))['yongshen']
                self.assertEqual(y['topic'],expected,q)
            r=ly.calculate(dict(sums=[7]*6,question=q,date='2024-03-01'))
            self.assertEqual(r['yong_shen']['liuqin'],'官鬼')

    def test_quotes(self):
        from app.textutil import sanitize_payload, sanitize_text, StreamSanitizer
        from app.core.engine import result_context
        hit = library.search('若甲年己月', '千里命稿')[0]
        self.assertEqual(hit['line'],2433)
        self.assertEqual(hit['snippet'], library.load_books()['千里命稿'].splitlines()[2432].strip())
        s = StreamSanitizer()
        for out in [sanitize_text(hit['snippet']), ''.join(s.feed(c) for c in hit['snippet'])]:
            self.assertIn('化格',out)
        r = sanitize_payload(birth('2024-09-10 12:00'))
        for p in r['tiaohou']['passages']:
            self.assertIn(f"第{p['line']}行",result_context(r))
            self.assertIn(p['text'], result_context(r))

    def test_pair(self):
        from app.core.hepan.relations import _double
        def pillar(g):
            return dict(gz=g, stem=g[0], branch=g[1], label='日柱')
        for a,b,expected in [('甲戌','己卯',True),('甲子','己丑',False)]:
            x,y = pillar(a),pillar(b)
            self.assertEqual(_double([x],[y])[0]['same_xun'],expected)
            self.assertEqual(_double([x],[y])[0]['extra_points'],0)
        self.assertFalse(_double([pillar('甲子')],[pillar('己卯')]))
        self.assertTrue(_double([pillar('甲子'),pillar('庚午')],[pillar('己丑')])[0]['breaks'])
        a,b=[dict(name=t,birth_datetime=t) for t in ['1990-03-01 12:00','1994-09-10 12:00']]
        def pair(x,y):
            return hepan.calculate(dict(profile_a=x,profile_b=y,relation_type='婚姻',as_of='2025-06-01'))
        r=pair(a,b)
        self.assertEqual(r['score'],pair(b,a)['score'])
        self.assertEqual(r['score'],round(sum(d['contribution'] for d in r['dimensions'])))
        self.assertTrue(r['wuxing']['support_details'])

    def test_leader(self):
        from app.core.qimen import chart,patterns as q
        for x in '戊己庚辛壬癸':
            for t,d,n in [(x,'丙','青龙返首'),('丙',x,'飞鸟跌穴')]:
                self.assertEqual(q._leader_pair(t,d,x)[0],('飞悖' if t=='庚' else '符悖') if x=='庚' else n)
            if x!='戊':
                self.assertIsNone(q._leader_pair('戊','丙',x))
                self.assertIsNone(q._leader_pair('丙','戊',x))
        c=chart.build_chart(datetime(2024,3,1,4),'')
        q.analyze(c)
        names=next(p for p in c['palaces'] if p['gong']==8)['pattern_names']
        self.assertIn('青龙返首',names)
        self.assertNotIn('飞悖',names)

    def test_versions(self):
        from app.core.ziwei import constants as c
        self.assertEqual(c.MAIN_BRIGHTNESS['天梁'][5],'陷')
        for date,m in [('03-22',2),('04-05',2),('04-06',3)]:
            r=chart(f'2023-{date} 00:00')
            self.assertEqual(r['lunar']['effective_month'],m)
        for t,y in [('09 22:59',2023),('09 23:00',2024),('10 00:00',2024)]:
            self.assertEqual(chart('2024-02-'+t)['lunar']['year'],y)
        r=chart('2023-03-22 00:00',2023)
        self.assertEqual(next(p['branch'] for p in r['palaces_out'] if p['changsheng']=='沐浴'),'酉')
        self.assertEqual(r['child_limit'],'命宫')
        self.assertEqual(chart('2023-03-22 00:00',2024)['current_daxian']['order'],0)
        r=chart('2022-02-01 00:00',2026)
        self.assertEqual(r['liunian']['stars'],dict(天德='卯',月德='午',丧门='申',吊客='辰'))
        for year,group in enumerate('廉破武阳 机梁紫阴 同机昌廉 阴同机巨 贪阴弼机 武贪梁曲 阳武阴同 巨阳曲昌 梁紫辅武 破巨阴贪'.split(),2024):
            r=chart(f'{year}-05-01 00:00',year)
            for obj in (r,r['liunian']):
                compact = ''.join('巨' if s['star']=='巨门' else s['star'][-1] if s['star'].startswith(('太','文','左','右','天')) else s['star'][0] for s in obj['sihua'])
                self.assertEqual(compact,group)

    def test_distance(self):
        def points(s,el='火'):
            return bazi._combo_bonus(list(s),[el])[0]
        self.assertEqual(points('卯戌'),3)
        self.assertEqual(points('卯丑戌'),0)
        self.assertEqual(points('寅丑午'),0)
        self.assertEqual(points('寅丑午戌'),7)
        self.assertEqual(points('寅子午戌'),0)
        self.assertLess(points('卯戌卯'),3)
        self.assertEqual(points('酉卯戌'),0)
        self.assertEqual(points('丑子寅午','土'),3)
        self.assertNotIn('卯戌六合',str(birth('2024-01-23 12:00')['strength']['basis']))

    def test_moon(self):
        for date,month in [('1914-11-17',10),('1916-02-03',1),('1920-11-10',10),('2057-09-28',9)]:
            t=datetime.fromisoformat(date)
            for n in range(30):
                r=cal.lunar_date(t+timedelta(days=n))
                self.assertEqual((r['month'],r['day']),(month,n+1))
            self.assertEqual(cal.lunar_date(t+timedelta(days=30))['day'],1)
        for hour,minute in [(12,30),(12,59),(23,59)]:
            d=datetime(2024,12,31,hour,minute,59)
            self.assertEqual(cal.jd_to_datetime(cal.julian_day(d)+0.7/86400),d+timedelta(seconds=1))

    def test_zw02(self):
        seen=set()
        for n in range(900):
            t=(datetime(2020,1,1)+timedelta(hours=2*n)).isoformat()
            c=chart(t)
            majors={s['name'] for s in c['palaces_out'][0]['major']}
            if '紫微' not in majors: continue
            other=next(iter(majors-{'紫微'}),'')
            if other in seen: continue
            r=zw.calculate(dict(birth_datetime=t.replace('T',' ')[:16]))
            self.assertEqual('独坐' in str(r['sections']),not other)
            self.assertIn(other,r['summary'])
            seen.add(other)
        self.assertEqual(seen,{'','破军','贪狼','天相','七杀','天府'})

    def test_zw03(self):
        for h,word in [('08','四正外'),('10','会照命宫')]:
            p=patterns(f'2020-01-01 {h}:00')['紫府同宫']
            self.assertIn(word,p['description'])
            if h=='08': self.assertEqual(p['level'],'neutral')

    def test_zw04(self):
        for t,hit in [('2020-01-25 10:00',False),('2020-01-02 04:00',True)]:
            p=patterns(t)['天同天梁格']
            self.assertEqual('文昌' in str(p['conditions']['bonus']),hit)
        for n in range(120):
            c=chart((datetime(2020,1,1)+timedelta(hours=2*n)).isoformat())
            for p in detect(c):
                for name,helper,stars in [('廉贞天相格','左辅',['左辅']),('日月同宫','昌曲',['文昌','文曲'])]:
                    if p['name']!=name: continue
                    b=next(i for i,pal in enumerate(c['palaces_by_branch']) if pal['name']==p['palaces'][0])
                    actual={s['name'] for j in (0,4,6,8) for s in c['palaces_by_branch'][(b+j)%12]['stars']}
                    self.assertEqual(helper in str(p['conditions']['bonus']),set(stars)<=actual)

    def test_zw05(self):
        p=patterns('2021-02-12 18:00')
        self.assertNotIn('禄马交驰',p)
        self.assertIn('禄马分别会命',p)
        self.assertIn('化禄同马',patterns('2020-01-10 16:00'))
        self.assertIn('禄马交驰',patterns('2024-02-10 00:00'))

    def test_zw06(self):
        seen=set()
        for y in [2021,2026,2028,2032,2024]:
            for n in range(240):
                t=(datetime(y,2,13)+timedelta(hours=2*n)).isoformat()
                c=chart(t)
                a=[s for b in (0,4,6,8) for s in c['palaces_by_branch'][(c['ming_branch']+b)%12]['stars'] if s['sihua'] in ('科','权')]
                if len(a)==2:
                    p=[p for p in detect(c) if p['name']=='科权双会']
                    self.assertEqual(len(p),1)
                    star=next(s['name'] for s in a if s['sihua']=='科')
                    self.assertIn(star,str(p))
                    seen.add(star)
                    break
        self.assertEqual(seen,{'文曲','文昌','右弼','左辅','武曲'})
        self.assertIn('科权双会',patterns('2021-02-13 04:00'))

    def test_zw07(self):
        p=patterns('2022-03-03 18:00')['石中隐玉']
        self.assertNotEqual(p['level'],'excellent')
        for year in range(2020,2025):
            for n in range(150):
                t=(datetime(year,3,1)+timedelta(hours=n*2)).isoformat()
                p=patterns(t).get('石中隐玉')
                if p and p['level']=='excellent':
                    self.assertFalse(p['conditions']['breaking'])
                    self.assertIn('科',''.join(p['conditions']['bonus']))
                    self.assertIn('禄',''.join(p['conditions']['bonus']))

    def test_zw08(self):
        a=patterns('2020-01-06 20:00')
        self.assertNotIn('君臣庆会',a)
        self.assertIn('辅弼拱主',a)
        self.assertIn('君臣庆会',patterns('2020-05-02 20:00'))

    def test_zw09(self):
        self.assertNotIn('府相朝垣',patterns('2020-01-01 02:00'))
        for t,where in [('2024-02-16 00:00','命宫'),('2024-08-10 12:00','迁移宫')]:
            p=patterns(t)['府相朝垣']
            self.assertIn(where,str(p['conditions']['breaking']))
            self.assertEqual(p['level'],'neutral')

    def test_zw10(self):
        for t,star in [('2020-01-10 12:00','擎羊'),('2022-10-25 08:00','铃星'),('2023-01-27 02:00','截空')]:
            p=next(v for k,v in patterns(t).items() if k in ('昌曲夹命','日月夹命'))
            self.assertIn(star,str(p['conditions']['breaking']))
            self.assertEqual(p['level'],'neutral')
        c=chart('2022-10-25 08:00')
        for name in ('地空','地劫','旬空','截空'):
            c['palaces_out'][0]['stars'].append(dict(name=name,sihua='',kind='sha'))
            p=next(v for v in detect(c) if v['name']=='昌曲夹命')
            self.assertIn(name,str(p['conditions']['breaking']))

    def test_zw11(self):
        for t,name in [('2020-03-25 16:00','火贪格'),('2020-08-20 00:00','铃贪格')]:
            self.assertNotIn(name,patterns(t))
        for t in ('2020-01-02 04:00','2021-03-17 12:00'):
            p=patterns(t)['火贪格']
            self.assertEqual(p['level'],'neutral')
            self.assertIn('贪狼陷',str(p['conditions']['breaking']))
            self.assertNotIn('必发',p['description'])
        p=patterns('2020-01-25 16:00')['铃贪格']
        self.assertNotEqual(p['level'],'excellent')

    def test_zw12(self):
        p=patterns('2020-02-01 00:00')['巨日同宫']
        self.assertNotEqual(p['level'],'excellent')
        self.assertIn('火星',str(p['conditions']['breaking']))
        p=patterns('2021-04-17 04:00')['机月同梁']
        self.assertIn('文昌化忌',str(p['conditions']['breaking']))
        self.assertEqual(p['level'],'caution')
        for n in range(120):
            names=patterns((datetime(2020,1,1)+timedelta(hours=2*n)).isoformat())
            self.assertFalse({'机月同梁三星会','机月同梁'}<=names.keys())

    def test_zw13(self):
        self.assertNotIn('巨火羊',patterns('2020-01-01 20:00'))
        self.assertNotIn('铃昌陀武',patterns('2020-01-26 22:00'))
        c=chart('2022-02-01 00:00')
        for pal in c['palaces_by_branch']:
            for star in pal['stars'][:]:
                if star['name'] in ('铃星','文昌','陀罗','武曲'):
                    pal['stars'].remove(star)
                    c['palaces_by_branch'][4]['stars'].append(star)
        c['current_daxian']={'branch_idx':4}
        for minor,grade in [(None,'neutral'),({'branch_idx':1},'neutral'),({'branch_idx':10},'caution')]:
            c['current_xiaoxian']=minor
            self.assertEqual(next(p for p in detect(c) if p['name']=='铃昌陀武')['level'],grade)

    def test_zw14(self):
        a=patterns('2021-02-13 04:00')
        self.assertNotIn('三奇加会',a)
        self.assertIn('三化会照',a)
        self.assertIn('科权双会',a)
        p=patterns('2021-04-14 20:00')['三奇加会']
        self.assertEqual(len(set(p['palaces'])),3)

    def test_zw15(self):
        for t,n in [('2020-01-26 12:00','武贪相对'),('2020-01-02 12:00','武贪同宫')]:
            a=patterns(t)
            self.assertNotIn('武贪格',a)
            self.assertEqual(a[n]['level'],'neutral')
        for i in range(600):
            t=(datetime(2020,1,1)+timedelta(hours=i*2)).isoformat()
            p=patterns(t).get('武贪格')
            if p:
                c=chart(t)
                self.assertTrue({c['ming_branch'],c['shen_branch']} & {1,7})
                break
        else: self.fail('未覆盖同守')

    def test_zw16(self):
        p=patterns('2026-02-18 16:00')
        self.assertNotIn('马头带箭',p)
        self.assertEqual(p['午宫擎羊']['level'],'caution')
        self.assertIn('午宫擎羊',patterns('2026-02-17 16:00'))
        self.assertIn('马头带箭',patterns('2006-02-27 16:00'))
        self.assertIn('午宫擎羊',patterns('2006-02-02 16:00'))

    def test_zw17(self):
        p=patterns('2020-01-01 02:00')['双禄朝垣']
        self.assertNotEqual(p['level'],'excellent')
        self.assertIn('地劫',str(p['conditions']['breaking']))
        c=chart('2021-10-07 02:00')
        def verdict():
            return next(p for p in detect(c) if p['name']=='羊陀夹忌')
        self.assertIn('权',str(verdict()['conditions']['bonus']))
        self.assertEqual(verdict()['level'],'neutral')
        for s in c['stars_all']:
            if s['sihua']=='禄': s['sihua']=''
        self.assertEqual(verdict()['level'],'caution')
        c['palaces_out'][0]['changsheng']='帝旺'
        self.assertEqual(verdict()['level'],'neutral')
        c['palaces_out'][0]['stars'].append(dict(name='地劫',sihua='',kind='sha'))
        self.assertEqual(verdict()['level'],'caution')

    def test_resource_chain(self):
        from app.core.engine import build_resource_context, result_context
        from app.textutil import sanitize_payload
        r = sanitize_payload(birth('2008-01-01 10:00'))
        ctx = result_context(r)
        reference = r['favorable']['case_references'][0]
        self.assertIn(reference['text'], str(r['sections']))
        for resources in [
            dict(focus_profile={'name':'甲'},focus_bazi_context=ctx),
            dict(focus_readings=[{'id':1, 'context':ctx}]),
        ]:
            output = build_resource_context(resources)
            self.assertIn(reference['text'],output)
            for p in r['tiaohou']['passages']:
                self.assertIn(p['text'],output)
        self.assertEqual(birth('2069-12-27 08:00')['favorable']['primary'],['水'])
        from app.core.hepan.fortune import _fav_set
        self.assertNotIn('火',_fav_set({'favorable':r['favorable']}))
        z=zw.calculate(dict(birth_datetime='2022-02-01 00:00',year=2026))
        self.assertIn('流曜',result_context(z))
        self.assertIn('小限',result_context(z))

    def test_chat_sources(self):
        from unittest.mock import patch
        from app import server
        profile = dict(id=1, name="甲某", birth_datetime="2024-09-10 12:00", gender="男")
        with patch.object(server.db, "list_profiles", return_value=[]), patch.object(
                server.db, "list_reading_meta", return_value=[]):
            r = server._collect_chat_resources(profile, "bazi", "请讲我的调候用神")
            self.assertEqual({h["line"] for h in r["library_hits"]}, {456,472})
            r = server._collect_chat_resources(None, "bazi", "《千里命稿》“若甲年己月”")
            self.assertEqual(r["library_hits"][0]["snippet"], library.load_books()["千里命稿"].splitlines()[2432].strip())

    def test_ziwei_assistance(self):
        direct = patterns("2020-05-02 20:00")
        for name in ("紫微入命", "君臣庆会"):
            self.assertTrue(direct[name]["conditions"]["breaking"])
            self.assertEqual(direct[name]["level"], "good")
        indirect = patterns("2020-01-06 20:00")
        self.assertNotEqual(indirect["紫微入命"]["level"], "excellent")
