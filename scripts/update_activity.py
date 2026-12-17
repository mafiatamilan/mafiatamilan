#!/usr/bin/env python3
"""Render visible GitHub contribution data without a third-party image API."""
import json, os, sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

DEST = Path(__file__).resolve().parents[1] / 'assets' / 'activity.svg'
QUERY = '''query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
  } }
}'''

def fetch(today):
    token = os.environ['GITHUB_TOKEN']
    start = today - timedelta(days=364)
    payload = {'query': QUERY, 'variables': {'login': 'mafiatamilan', 'from': start.isoformat()+'T00:00:00Z', 'to': datetime.now(timezone.utc).isoformat()}}
    request = Request('https://api.github.com/graphql', data=json.dumps(payload).encode(), headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json', 'User-Agent': 'mafiatamilan-profile-activity'})
    with urlopen(request, timeout=40) as response:
        result = json.load(response)
    if result.get('errors') or not result.get('data', {}).get('user'):
        raise RuntimeError('GitHub GraphQL did not return a valid contribution calendar')
    calendar = result['data']['user']['contributionsCollection']['contributionCalendar']
    raw = {date.fromisoformat(day['date']): int(day['contributionCount']) for week in calendar['weeks'] for day in week['contributionDays']}
    if not raw:
        raise RuntimeError('GitHub returned an empty calendar')
    return [(start+timedelta(days=i), raw.get(start+timedelta(days=i), 0)) for i in range(365)]

def streaks(values):
    longest = run = 0
    for count in values:
        run = run+1 if count else 0
        longest = max(longest, run)
    current = 0
    end = len(values) - (1 if values and not values[-1] else 0)
    for count in reversed(values[:end]):
        if not count: break
        current += 1
    return current, longest

def render(days=None, demo=False):
    def t(x,y,content,size=14,color='#c4d7e9',weight=400,other=''):
        return f'<text x="{x}" y="{y}" font-family="DejaVu Sans,Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}" {other}>{escape(str(content))}</text>'
    b = '''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="225" viewBox="0 0 900 225"><defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#111b2a"/><stop offset="1" stop-color="#14283b"/></linearGradient><linearGradient id="bar" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#315f97"/><stop offset="1" stop-color="#9ee8ff"/></linearGradient></defs><rect x="1" y="1" width="898" height="223" rx="17" fill="url(#bg)" stroke="#30475c"/>'''
    b += t(22,31,'Contribution activity',20,'#edf6ff',700)
    if days is None:
        b += t(878,30,'Awaiting first sync',12,'#9adfff',400,'text-anchor="end"')
        b += '<path d="M22 50H878" stroke="#30475c"/>' + t(450,116,'The chart will appear after the first successful GitHub Actions run.',14,'#b9cde0',400,'text-anchor="middle"')+t(450,145,'View the native contribution calendar on GitHub in the meantime.',12,'#8da9c2',400,'text-anchor="middle"')
        return b+'</svg>'
    vals=[v for _,v in days]; current,longest=streaks(vals)
    b+=t(878,30,'PREVIEW · DEMO DATA' if demo else 'Last 365 days · '+days[-1][0].isoformat(),11,'#a6bdd4',400,'text-anchor="end"')
    b+='<path d="M22 44H878" stroke="#30475c"/>'
    for x,value,label in [(24,sum(vals),'Contributions'),(172,current,'Current streak · days'),(320,longest,'Longest streak · days')]:
        b+=t(x,78,f'{value:,}',29,'#edf6ff',700)+t(x,96,label,11,'#9fb8ce')
    # last 90 daily counts, no invented smoothing
    data=days[-90:]; maxval=max(1,max(v for _,v in data)); x0=24; y0=189; chart_h=67; plotw=852; step=plotw/len(data)
    b+=t(878,95,'Daily activity · last 90 days',11,'#9fb8ce',400,'text-anchor="end"')
    for frac in (0,.5,1):
        y=y0-chart_h*frac; b+=f'<path d="M24 {y:.2f}H876" stroke="#30475c" stroke-dasharray="3 4"/>'
    for i,(d,v) in enumerate(data):
        height=max(1.5,chart_h*v/maxval); x=x0+i*step
        fill='url(#bar)' if v else '#2b4055'
        b+=f'<rect x="{x:.2f}" y="{y0-height:.2f}" width="{step-2:.2f}" height="{height:.2f}" rx="1.6" fill="{fill}"><title>{d.isoformat()}: {v} contributions</title></rect>'
    for i in (0,29,59,len(data)-1):
        if i>=len(data): continue
        x=x0+i*step; anchor='end' if i==len(data)-1 else 'start'; b+=t(x+(step if anchor=='end' else 0),208,data[i][0].strftime('%b %d'),10,'#8da9c2',400,f'text-anchor="{anchor}"')
    return b+'</svg>'

def main():
    today=datetime.now(timezone.utc).date()
    if '--initial' in sys.argv:
        output=render()
    else:
        output=render(fetch(today))
    # Only replace a previous chart after a successful response and render.
    tmp=DEST.with_suffix('.tmp'); tmp.write_text(output, encoding='utf-8'); tmp.replace(DEST)

if __name__=='__main__': main()
