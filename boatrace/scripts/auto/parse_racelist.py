import re, json, sys, html

def txt(s):
    s=re.sub(r'<br\s*/?>',' ',s)
    s=re.sub(r'<[^>]+>',' ',s)
    return re.sub(r'\s+',' ',html.unescape(s)).strip()

def parse(path):
    h=open(path,encoding='utf-8').read()
    m=re.search(r'<title>(.*?)</title>',h,re.S)
    title=re.sub(r'\s+',' ',html.unescape(m.group(1))).strip() if m else ''
    race_class=''
    for t in re.findall(r'<h\d[^>]*>(.*?)</h\d>',h,re.S):
        tt=txt(t)
        if re.search(r'(1800m|1200m|2000m)',tt):
            race_class=tt
    bodies=re.findall(r'<tbody[^>]*>(.*?)</tbody>',h,re.S)
    entries=[]
    for body in bodies:
        rows=re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S)
        if not rows: continue
        r0=rows[0]
        bm=re.search(r'is-boatColor(\d)[^>]*rowspan="4">(.*?)</td>',r0,re.S)
        if not bm: continue
        no=int(bm.group(1))
        tds0=re.findall(r'<td[^>]*>(.*?)</td>',r0,re.S)
        vals=[txt(t) for t in tds0]
        info=vals[2]
        tm=re.search(r'(\d{4})\s*/\s*(A1|A2|B1|B2)\s*(.+?)\s*(\S+/\S+)\s*(\d+)歳/([\d.]+)kg',info)
        toban,grade,name,branch,age,weight=tm.groups() if tm else ('','','','','','')
        fl=vals[3].split(' ')
        nat=vals[4].split(' ')
        loc=vals[5].split(' ')
        mot=vals[6].split(' ')
        bot=vals[7].split(' ')
        # 今節成績: rows 1,2,3 cells
        # 出走表の「レースNo（艇番色）／進入コース／STタイミング／成績」14列（初日〜最終日・1日2レース分）
        #   row0 は 先頭の rowspan=4 セル8個のあと 14 セル（列 j がそのまま14列に対応）
        #   row1（進入コース）・row2（ST）・row3（着順）は 14 セルのみ
        #   → 列位置 j で突き合わせる（旧実装は row0 の艇番色セルの出現順 i を使い、
        #     空き列（＝その日は出走なし）があると以降の進入コース・ST・着順が1列ずつズレていた）
        series=[]
        if len(rows)>=4:
            r0s=re.findall(r'<td[^>]*>.*?</td>',rows[0],re.S)
            r1=re.findall(r'<td[^>]*>(.*?)</td>',rows[1],re.S)
            r2=re.findall(r'<td[^>]*>(.*?)</td>',rows[2],re.S)
            r3=re.findall(r'<td[^>]*>(.*?)</td>',rows[3],re.S)
            s0=len(r0s)-len(r1)-1   # 先頭の rowspan セル8個＋空セパレータ1個＝9番目から14列、末尾の「早見」を除く（24-14-1=9）
            for j in range(min(len(r1),len(r2),len(r3))):
                c0=r0s[s0+j] if s0+j < len(r0s) else ''
                rn=txt(c0)
                if not rn or rn=='&nbsp;':
                    continue
                series.append({'r':rn,'course':txt(r1[j]),'st':txt(r2[j]),'finish':txt(r3[j])})
        entries.append({
            'no':no,'toban':toban,'grade':grade,'name':re.sub(r'\s+','',name),'branch':branch,'age':age,'weight':weight,
            'F':fl[0] if fl else '','L':fl[1] if len(fl)>1 else '','ST':fl[2] if len(fl)>2 else '',
            'nat_rate':nat[0] if nat else '','nat_2':nat[1] if len(nat)>1 else '','nat_3':nat[2] if len(nat)>2 else '',
            'loc_rate':loc[0] if loc else '','loc_2':loc[1] if len(loc)>1 else '','loc_3':loc[2] if len(loc)>2 else '',
            'motor_no':mot[0] if mot else '','motor_2':mot[1] if len(mot)>1 else '','motor_3':mot[2] if len(mot)>2 else '',
            'boat_no':bot[0] if bot else '','boat_2':bot[1] if len(bot)>1 else '','boat_3':bot[2] if len(bot)>2 else '',
            'series':series,
        })
    return {'title':title,'race_class':race_class,'entries':entries}

if __name__=='__main__':
    print(json.dumps(parse(sys.argv[1]),ensure_ascii=False,indent=1))
