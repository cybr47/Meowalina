#!/usr/bin/env python3
"""Meowalina 0.3.1: user-space Catalina-inspired Cinnamon transformation."""
import argparse
import ast
import configparser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from symbolic_icons import apply_symbols, REV as SYMBOL_REV, MAPPING

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
DATA = Path(os.environ.get('XDG_DATA_HOME', HOME / '.local/share'))
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME', HOME / '.config'))
STATE = DATA / 'meowalina'
THEME = HOME / '.themes/Meowalina-Catalina'
ICONS = DATA / 'icons/Meowalina-Icons'
DOCK = DATA / 'plank/themes/Meowalina'
APPLETS = DATA / 'cinnamon/applets'
TITLE = 'meowalina-title@cybr47'
CLOCK = 'meowalina-clock@cybr47'
CONTROL = 'meowalina-control@cybr47'
SEARCH = 'meowalina-search@cybr47'
AUTOSTART = CONFIG / 'autostart/meowalina-plank.desktop'
CIN = 'org.cinnamon'
PLANK = 'net.launchpad.plank.dock.settings:/net/launchpad/plank/docks/dock1/'
ASSETS = {
    'theme': ('B00merang-Project/macOS-Catalina', 'e138f0ff5340342c5ac09dd5460abe587ac3c2de', ''),
    'icons': ('kem-a/Catalina-reloaded', 'cbc130c1339da759dc23508545d347863f59888d', ''),
    'symbols': ('brendanballon/sfsymbols-svg', SYMBOL_REV, 'symbols/'),
}
LIMIT = 2_000_000_000
PANEL_CSS = '''
/* Meowalina: thin, neutral Catalina-style menu bar. */
#panel { background-color: rgba(246,246,248,0.96); color: #252525; border: 0; box-shadow: none; }
#panel .applet-box { color: #252525; background-color: transparent; border: 0; box-shadow: none; padding: 0 5px; }
#panel .applet-box:hover { background-color: rgba(0,0,0,0.08); }
#panel .applet-label, #panel .applet-icon { color: #252525; }
#panel .system-status-icon { color: #252525; }
#panel .meowalina-title .applet-label { font-weight: bold; }
#panel .meowalina-clock .applet-label { font-weight: normal; font-size: 13px; }
'''

def cmd(*args):
    return subprocess.check_output(args, text=True).strip()

def get(schema, key):
    return cmd('gsettings', 'get', schema, key)

def setkey(schema, key, value):
    cmd('gsettings', 'set', schema, key, value)

def array(value):
    return ast.literal_eval(value.removeprefix('@as '))

def panel_icon_sizes(raw, panel_id):
    sizes=json.loads(ast.literal_eval(raw))
    if not isinstance(sizes,list):raise ValueError('Invalid panel sizes')
    row=next((x for x in sizes if x.get('panelId')==panel_id),None)
    if row is None:
        row={'panelId':panel_id,'left':16,'center':16,'right':16};sizes.append(row)
    row['right']=16
    return repr(json.dumps(sizes))


def panel_plan(panels, applets, heights, hides, next_id):
    if not panels:
        raise RuntimeError('No Cinnamon panel found')
    # Prefer the existing top panel on monitor 0.
    chosen = next((p for p in panels if p.split(':')[1:] == ['0','top']), panels[0])
    pid, monitor, _ = chosen.split(':')
    panel = 'panel' + pid
    if any(p != chosen and p.split(':')[1:] == [monitor,'top'] for p in panels):
        raise RuntimeError('Another top panel already occupies this monitor')
    newpanels = [f'{pid}:{monitor}:top' if p == chosen else p for p in panels]
    def replace(items, value):
        return [s for s in items if not s.startswith(pid + ':')] + [pid + ':' + value]
    rows = [x.split(':') for x in applets]
    menu_ids = {'menu@cinnamon.org','classic-menu@fredcw'}
    excluded = menu_ids | {TITLE,CLOCK,CONTROL,SEARCH,'calendar@cinnamon.org',
        'grouped-window-list@cinnamon.org','window-list@cinnamon.org',
        'panel-launchers@cinnamon.org','separator@cinnamon.org',
        'maximus-window-title@klangman','MaximusWindowTitle@klangman',
        'active-window-title@afiefsky'}
    # Keep the configured Apple/Classic Menu instance and all native status applets.
    menu = next((r for r in rows if len(r) >= 5 and r[0] == panel and r[3] in menu_ids), None)
    next_id = max([next_id] + [int(r[4])+1 for r in rows if len(r) >= 5 and r[4].isdigit()])
    if menu is None:
        menu = [panel,'left','0','menu@cinnamon.org',str(next_id)]
        next_id += 1
    menu[1:3] = ['left','0']
    title = [panel,'left','1',TITLE,str(next_id)]
    next_id += 1
    kept = []
    for r in rows:
        if len(r) < 5 or r[0] != panel:
            kept.append(':'.join(r)); continue
        if r[3] in excluded:
            continue
        if r[1] == 'left':
            r[2] = str(int(r[2])+2)
        kept.append(':'.join(r))
    end = max([-1] + [int(r.split(':')[2]) for r in kept if r.startswith(panel+':right:')]) + 1
    control = [panel,'right',str(end),CONTROL,str(next_id)]
    clock = [panel,'right',str(end+1),CLOCK,str(next_id+1)]
    search = [panel,'right',str(end+2),SEARCH,str(next_id+2)]
    return newpanels, [':'.join(menu),':'.join(title)]+kept+[':'.join(control),':'.join(clock),':'.join(search)], replace(heights,'24'), replace(hides,'false'), next_id+3

def fetch(kind, temp):
    repo, rev, sub = ASSETS[kind]
    archive = temp / (kind+'.tar.gz')
    with urllib.request.urlopen(f'https://codeload.github.com/{repo}/tar.gz/{rev}', timeout=60) as response, archive.open('wb') as out:
        total = 0
        while chunk := response.read(1024*1024):
            total += len(chunk)
            if total > 300_000_000:
                raise RuntimeError('Download exceeds safety limit')
            out.write(chunk)
    dest = temp / kind
    dest.mkdir()
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        root = members[0].name.split('/')[0]
        prefix = root+'/'+sub if sub else root+'/'
        chosen = [m for m in members if m.name.startswith(prefix)]
        if kind == 'symbols':
            wanted={prefix+name+'.svg' for name in MAPPING}
            chosen=[m for m in chosen if m.name in wanted and m.isfile()]
            if len(chosen)!=len(wanted): raise RuntimeError('Missing SF symbol sources')
        if not chosen or sum(m.size for m in chosen) > 600_000_000:
            raise RuntimeError('Invalid or oversized asset archive')
        # Extract only required subtree, never run upstream installers.
        for m in chosen:
            if m.issym() or m.islnk():
                from posixpath import normpath, dirname, isabs
                target = normpath(dirname(m.name)+'/'+m.linkname) if m.issym() else normpath(m.linkname)
                if isabs(m.linkname) or not target.startswith(prefix):
                    raise RuntimeError('Asset link escapes selected subtree: '+m.name)
        tar.extractall(dest, members=chosen, filter='data')
    archive.unlink()
    return dest / root / sub

def copy_theme(src, dest):
    for name in ('gtk-3.0/gtk.css','gtk-4.0/gtk.css','cinnamon/cinnamon.css','index.theme'):
        if not (src/name).is_file(): raise RuntimeError('Missing theme component: '+name)
    dest.mkdir()
    for name in ('gtk-2.0','gtk-3.0','gtk-4.0','cinnamon','index.theme','LICENSE','LICENSE.md','CREDITS','README.md'):
        p=src/name
        if p.is_dir(): shutil.copytree(p,dest/name,symlinks=True)
        elif p.is_file(): shutil.copy2(p,dest/name)
    css=dest/'cinnamon/cinnamon.css'
    if css.is_symlink():
        content=css.read_text(); css.unlink(); css.write_text(content)
    with css.open('a') as f: f.write(PANEL_CSS)

def prepare_icons(src, dest):
    if not (src/'index.theme').is_file(): raise RuntimeError('Invalid icon theme')
    shutil.copytree(src,dest,symlinks=True,ignore=shutil.ignore_patterns('.git','.github','templates','install.sh','find-broken-links.sh','icon-theme.cache'))
    p=dest/'index.theme'
    s=p.read_text()
    s=re.sub(r'(?m)^Name=.*$', 'Name=Meowalina Catalina Icons', s, count=1)
    # Preserve the source theme's fallback and add Mint's stock icons.
    s=re.sub(r'(?m)^Inherits=.*$', 'Inherits=Mint-Y,Adwaita,hicolor', s, count=1)
    p.write_text(s)

def import_symbols(args, temp, theme):
    local=getattr(args,'symbols_dir',None)
    enabled=getattr(args,'sf_symbols',False)
    if local or enabled:
        source=Path(local).resolve() if local else fetch('symbols',temp)
        print('Imported symbolic icon aliases:',apply_symbols(source,theme))
    else:
        # Original status artwork is independent of the optional Apple SVG import.
        print('Installed native status icon fixes:',apply_symbols(None,theme))


def verify_catalina_icons(path):
    """Check critical application aliases resolve to the actual theme artwork."""
    apps=path/'scalable/apps'
    finder=apps/'file-manager.svg'
    if not finder.is_file(): raise RuntimeError('Missing Catalina Finder artwork')
    for alias in ('nemo','system-file-manager','org.gnome.Nautilus','thunar'):
        if (apps/(alias+'.svg')).resolve(strict=True)!=finder.resolve(strict=True):
            raise RuntimeError('Incorrect Finder alias: '+alias)
    for name in ('firefox','thunderbird','systemsettings'):
        if not (apps/(name+'.svg')).is_file(): raise RuntimeError('Missing application icon: '+name)

def update_icons(args):
    """Replace only the owned icon pack; keep desktop and original rollback state."""
    if os.geteuid()==0: raise RuntimeError('Run as normal desktop user, not sudo.')
    state_file=STATE/'state.json'
    if not state_file.is_file() or not ICONS.is_dir() or ICONS.is_symlink():
        raise RuntimeError('Meowalina icon pack not installed; use install.sh first.')
    state=json.loads(state_file.read_text())
    if str(ICONS) not in state['created']:
        raise RuntimeError('Existing icon folder is not owned by Meowalina.')
    schema='org.cinnamon.desktop.interface'
    previous=get(schema,'icon-theme')
    with tempfile.TemporaryDirectory(prefix='.meowalina-icons-',dir=ICONS.parent) as d:
        temp=Path(d)
        new=temp/'new'; old=temp/'old'
        prepare_icons(Path(args.icons_dir).resolve() if args.icons_dir else fetch('icons',temp),new)
        verify_catalina_icons(new)
        import_symbols(args,temp,new)
        if shutil.which('gtk-update-icon-cache'):
            subprocess.run(['gtk-update-icon-cache','-f','-t',str(new)],check=False)
        # Switch away briefly to invalidate GTK's icon-theme cache.
        changed=previous==repr(ICONS.name)
        if changed: setkey(schema,'icon-theme',repr('Mint-Y'))
        try:
            ICONS.rename(old)
            try: new.rename(ICONS)
            except BaseException:
                old.rename(ICONS);raise
            try:
                if changed: setkey(schema,'icon-theme',previous)
            except BaseException:
                ICONS.rename(new);old.rename(ICONS);raise
        except BaseException:
            if changed: setkey(schema,'icon-theme',previous)
            raise
    print('Meowalina Catalina icons updated. Restart Plank or log out if old icons remain cached.')

def dock_theme():
    # Plank 0.11.178 uses int(IndicatorSize*icon_size/10) as the solid-circle
    # diameter. At 48px, 0.85 gives 4px (plus stroke), rather than 24px.
    return '''[PlankTheme]
TopRoundness=4
BottomRoundness=0
LineWidth=1
OuterStrokeColor=100;;100;;105;;75
InnerStrokeColor=255;;255;;255;;65
FillStartColor=190;;190;;196;;178
FillEndColor=190;;190;;196;;178

[PlankDockTheme]
HorizPadding=1.5
TopPadding=1.8
BottomPadding=2.5
ItemPadding=2.5
SeparatorPadding=1
IndicatorStyle=2
IndicatorSize=0.85
IndicatorColor=35;;35;;35;;255
IconShadowSize=0
GlowSize=30
GlowTime=6000
GlowPulseTime=1500
UrgentHueShift=0
LaunchBounceTime=400
UrgentBounceTime=600
FadeOpacity=1
HideTime=220
'''

def save(state):
    tmp=STATE/'state.tmp'
    tmp.write_text(json.dumps(state,indent=2)); tmp.replace(STATE/'state.json')

def owned_paths():
    return (THEME,ICONS,DOCK,APPLETS/TITLE,APPLETS/CLOCK,APPLETS/CONTROL,APPLETS/SEARCH,
            AUTOSTART, HOME/'.config/autostart/meowalina-plank.desktop')

def rollback():
    file=STATE/'state.json'
    if not file.exists():
        if STATE.exists(): raise RuntimeError('Missing rollback state; do not delete files blindly.')
        print('No Meowalina installation found.'); return
    state=json.loads(file.read_text())
    errors=[]
    for schema,key,value in reversed(state['settings']):
        try: setkey(schema,key,value)
        except Exception as e: errors.append(str(e))
    if errors: raise RuntimeError('Rollback incomplete; backup retained: '+'; '.join(errors))
    for entry in reversed(state['created']):
        p=Path(entry)
        if p not in owned_paths(): raise RuntimeError('Unexpected path in rollback state')
        if p.is_symlink() or p.is_file(): p.unlink()
        elif p.is_dir(): shutil.rmtree(p)
    shutil.rmtree(STATE)
    print('Previous desktop settings restored.')

def startup_exists():
    for p in (CONFIG/'autostart').glob('*.desktop'):
        cp=configparser.ConfigParser(interpolation=None,strict=False)
        try:
            cp.read(p); e=cp['Desktop Entry']
            if e.get('Hidden','false').lower()=='true' or e.get('X-GNOME-Autostart-enabled','true').lower()=='false': continue
            # A desktop-specific or conditional entry may not start on this PC.
            if e.get('OnlyShowIn') or e.get('NotShowIn') or e.get('AutostartCondition'): continue
            if re.match(r'^(?:\S*/)?plank(?:\s|$)',e.get('Exec','')): return True
        except (OSError,KeyError,configparser.Error): pass
    return False

def clock_font():
    if shutil.which('fc-list'):
        try:
            families=cmd('fc-list','-f','%{family}\n').splitlines()
            for name in ('SF Pro Text','SF Pro','SF Pro Display','San Francisco'):
                if any(name in line.split(',') for line in families): return name
        except (OSError,subprocess.CalledProcessError): pass
    return 'Sans'

def install(args):
    if not args.check_only:
        if os.geteuid()==0: raise RuntimeError('Run as normal desktop user, not sudo.')
        if 'cinnamon' not in os.environ.get('XDG_CURRENT_DESKTOP','').lower(): raise RuntimeError('Run in a Cinnamon desktop session.')
        if os.environ.get('XDG_SESSION_TYPE')=='wayland': raise RuntimeError('Plank requires X11.')
        if not shutil.which('plank'): raise RuntimeError('Install Plank Reloaded first.')
    if shutil.disk_usage(HOME).free < LIMIT: raise RuntimeError('Need 2 GB free for safe staging.')
    with tempfile.TemporaryDirectory(prefix='.meowalina-',dir=HOME) as d:
        temp=Path(d)
        copy_theme(Path(args.theme_dir).resolve() if args.theme_dir else fetch('theme',temp),temp/'prepared-theme')
        prepare_icons(Path(args.icons_dir).resolve() if args.icons_dir else fetch('icons',temp),temp/'prepared-icons')
        if not args.icons_dir: verify_catalina_icons(temp/'prepared-icons')
        import_symbols(args,temp,temp/'prepared-icons')
        size=int(cmd('du','-sb',str(temp)).split()[0])
        if size>1_500_000_000: raise RuntimeError('Staging exceeds 1.5 GB safety budget')
        if args.check_only:
            print('Asset layout validated; staging bytes:',size); return
        # Upgrade the previous preview after staging. Restore the original
        # baseline first so the new uninstall still restores pre-Meowalina settings.
        if STATE.exists(): rollback()
        for p in owned_paths():
            if p.exists() or p.is_symlink(): raise RuntimeError('Existing path would be overwritten: '+str(p))
        plan=panel_plan(array(get(CIN,'panels-enabled')),array(get(CIN,'enabled-applets')),
                        array(get(CIN,'panels-height')),array(get(CIN,'panels-autohide')),int(get(CIN,'next-applet-id')))
        changes=[(CIN,'panels-enabled',repr(plan[0])),(CIN,'panels-height',repr(plan[2])),
                 (CIN,'panels-autohide',repr(plan[3])),(CIN,'next-applet-id',str(plan[4])),
                 (CIN,'enabled-applets',repr(plan[1])),
                 ('org.cinnamon.theme','name',repr(THEME.name)),
                 ('org.cinnamon.desktop.interface','gtk-theme',repr(THEME.name)),
                 ('org.cinnamon.desktop.interface','icon-theme',repr(ICONS.name)),
                 ('org.cinnamon.desktop.wm.preferences','button-layout',repr('close,minimize,maximize:'))]
        for k,v in {'theme':repr('Meowalina'),'position':repr('bottom'),'alignment':repr('center'),
                    'icon-size':'48','zoom-enabled':'true','zoom-percent':'150','pinned-only':'false',
                    'current-workspace-only':'false','hide-mode':repr('intelligent'),'gap-size':'0'}.items():
            changes.append((PLANK,k,v))
        # Preserve other panels' icon-size configuration.
        selected=next((x for x in plan[0] if x.split(':')[1:]==['0','top']),plan[0][0])
        try:
            raw=get(CIN,'panel-zone-symbolic-icon-sizes')
            changes.append((CIN,'panel-zone-symbolic-icon-sizes',panel_icon_sizes(raw,int(selected.split(':')[0]))))
        except (ValueError,TypeError,subprocess.CalledProcessError):
            print('Panel icon-size setting unavailable; retaining current sizes.')
        old=[(s,k,get(s,k)) for s,k,_ in changes]
        STATE.mkdir(parents=True)
        state={'version':'0.3.1','settings':old,'created':[]}
        save(state)
        try:
            def own(path, source=None):
                path.parent.mkdir(parents=True,exist_ok=True)
                state['created'].append(str(path)); save(state)
                if source:
                    if source.parent==temp: shutil.move(str(source),str(path))
                    else: shutil.copytree(source,path,symlinks=True)
                else: path.mkdir()
            own(THEME,temp/'prepared-theme')
            own(ICONS,temp/'prepared-icons')
            own(DOCK); (DOCK/'dock.theme').write_text(dock_theme())
            shutil.copy2(ROOT/'lockscreen.py',STATE/'lockscreen.py')
            for uuid in (TITLE,CLOCK,CONTROL,SEARCH): own(APPLETS/uuid,ROOT/'applets'/uuid)
            clock_css=APPLETS/CLOCK/'stylesheet.css'
            clock_css.write_text(clock_css.read_text()+'\n.meowalina-clock .applet-label { font-family: "'+clock_font()+'"; }\n')
            if not startup_exists():
                AUTOSTART.parent.mkdir(parents=True,exist_ok=True)
                state['created'].append(str(AUTOSTART)); save(state)
                AUTOSTART.write_text('[Desktop Entry]\nType=Application\nName=Meowalina Dock\nExec=plank\nTryExec=plank\nHidden=false\nX-GNOME-Autostart-enabled=true\nX-GNOME-Autostart-Delay=3\n')
            for s,k,v in changes: setkey(s,k,v)
        except BaseException:
            rollback(); raise
    # Plank normally enforces a single instance; do not kill it or remove pins.
    if not args.no_launch:
        try: subprocess.Popen(['plank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        except OSError: print('Plank could not launch; start it from the menu.')
    print('Meowalina 0.3.1 installed. Reboot or restart Cinnamon if the applets need refreshing.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['install','uninstall','icons','lockscreen'])
    p.add_argument('--check-only',action='store_true')
    p.add_argument('--no-launch',action='store_true')
    p.add_argument('--theme-dir')
    p.add_argument('--icons-dir')
    symbols=p.add_mutually_exclusive_group()
    symbols.add_argument('--sf-symbols',action='store_true',help='Import pinned third-party Apple SVG exports for personal use where permitted')
    symbols.add_argument('--symbols-dir',help='Import a local authorized SVG directory')
    args=p.parse_args()
    if args.action=='uninstall': rollback()
    elif args.action=='icons': update_icons(args)
    elif args.action=='lockscreen':
        subprocess.run(['/usr/bin/python3',str(STATE/'lockscreen.py')],check=True)
    else: install(args)

if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('Meowalina: '+str(e))
