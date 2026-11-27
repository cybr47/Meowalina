import configparser
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from argparse import Namespace
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import meowalina as m

class Tests(unittest.TestCase):
    def test_panel(self):
        p,a,h,hide,n=m.panel_plan(['1:0:bottom'],['panel1:left:0:classic-menu@fredcw:3','panel1:left:1:grouped-window-list@cinnamon.org:4','panel1:right:0:sound@cinnamon.org:5','panel1:right:1:calendar@cinnamon.org:6'],['1:40'],['1:true'],7)
        self.assertEqual(p,['1:0:top'])
        self.assertEqual(h,['1:24'])
        self.assertEqual(hide,['1:false'])
        self.assertIn('panel1:left:0:classic-menu@fredcw:3',a)
        self.assertIn('panel1:right:0:sound@cinnamon.org:5',a)
        self.assertFalse(any('grouped-window-list' in x or 'calendar@cinnamon' in x for x in a))
        self.assertEqual(sum(m.CONTROL in x for x in a),1)
        self.assertEqual(sum(m.CLOCK in x for x in a),1)
        self.assertEqual(sum(m.SEARCH in x for x in a),1)
        self.assertEqual(n,11)
    def test_empty_array(self):
        self.assertEqual(m.array('@as []'),[])
    def test_indicator(self):
        p=configparser.ConfigParser()
        p.read_string(m.dock_theme())
        d=p['PlankDockTheme']
        self.assertEqual(d.getint('IndicatorStyle'),2)
        for icon in (32,48,64):
            diameter=int(d.getfloat('IndicatorSize')*icon/10)
            self.assertTrue(2<=diameter<=5)
        self.assertGreater(d.getfloat('BottomPadding'),2)
        self.assertGreater(p['PlankTheme'].getint('LineWidth'),0)
        self.assertGreater(d.getint('GlowTime'),0)
    def test_install_and_rollback(self):
        for fail in (False,True):
            with tempfile.TemporaryDirectory() as d:
                home=Path(d);data=home/'.local/share';config=home/'.config'
                src=home/'source';icons=home/'icons';icons.mkdir()
                (icons/'index.theme').write_text('[Icon Theme]\nName=Test\nInherits=hicolor\n')
                for name in ('gtk-3.0/gtk.css','gtk-4.0/gtk.css','cinnamon/cinnamon.css','index.theme'):
                    f=src/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('test')
                values={(m.CIN,'panels-enabled'):"['1:0:bottom']",(m.CIN,'enabled-applets'):"['panel1:left:0:menu@cinnamon.org:0']",(m.CIN,'panels-height'):"['1:40']",(m.CIN,'panels-autohide'):"['1:false']",(m.CIN,'next-applet-id'):'1'}
                def get(s,k):return values.setdefault((s,k),"'original'")
                fired=False
                def setkey(s,k,v):
                    nonlocal fired
                    if fail and k=='gtk-theme' and not fired:
                        fired=True;raise RuntimeError('simulated write failure')
                    values[s,k]=v
                with patch.multiple(m,HOME=home,DATA=data,CONFIG=config,STATE=data/'meowalina',THEME=home/'.themes/Meowalina-Catalina',ICONS=data/'icons/Meowalina-Icons',DOCK=data/'plank/themes/Meowalina',APPLETS=data/'cinnamon/applets',AUTOSTART=config/'autostart/meowalina-plank.desktop',get=get,setkey=setkey),patch.object(m.os,'geteuid',return_value=1000),patch.dict(m.os.environ,{'XDG_CURRENT_DESKTOP':'X-Cinnamon','XDG_SESSION_TYPE':'x11'}),patch.object(m.shutil,'which',return_value='/usr/bin/plank'),patch.object(m.shutil,'disk_usage',return_value=type('Disk',(),{'free':3_000_000_000})()),patch.object(m,'clock_font',return_value='Sans'):
                    args=Namespace(check_only=False,no_launch=True,theme_dir=str(src),icons_dir=str(icons))
                    if fail:
                        with self.assertRaises(RuntimeError):m.install(args)
                    else:
                        m.install(args)
                        self.assertTrue(m.THEME.exists())
                        self.assertTrue((m.APPLETS/m.CONTROL/'applet.js').exists())
                        self.assertTrue(m.AUTOSTART.exists())
                        self.assertIn('Exec=plank',m.AUTOSTART.read_text())
                        # Reinstall/upgrade without losing the original settings.
                        m.install(args)
                        m.rollback()
                    self.assertFalse(m.STATE.exists())
                    self.assertFalse(m.THEME.exists())
                    self.assertFalse(m.AUTOSTART.exists())
                    self.assertTrue(src.exists() and icons.exists())
                    self.assertEqual(values[m.CIN,'panels-enabled'],"['1:0:bottom']")
    def test_disabled_autostart(self):
        with tempfile.TemporaryDirectory() as d:
            config=Path(d);p=config/'autostart';p.mkdir()
            f=p/'plank.desktop'
            with patch.object(m,'CONFIG',config):
                f.write_text('[Desktop Entry]\nExec=plank\nHidden=true\n')
                self.assertFalse(m.startup_exists())
                f.write_text('[Desktop Entry]\nExec=plank\nHidden=false\n')
                self.assertTrue(m.startup_exists())
    def test_icon_only_upgrade(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d); state=home/'state';state.mkdir()
            icons=home/'Meowalina-Icons';icons.mkdir()
            (icons/'old-marker').write_text('old')
            (state/'state.json').write_text(__import__('json').dumps({'created':[str(icons)],'settings':[]}))
            source=home/'source';apps=source/'scalable/apps';apps.mkdir(parents=True)
            (source/'index.theme').write_text('[Icon Theme]\nName=Test\nInherits=hicolor\n')
            for name in ('file-manager','firefox','thunderbird','systemsettings'):
                (apps/(name+'.svg')).write_text('<svg/>')
            for alias in ('nemo','system-file-manager','org.gnome.Nautilus','thunar'):
                (apps/(alias+'.svg')).symlink_to('file-manager.svg')
            args=Namespace(icons_dir=str(source))
            with patch.multiple(m,ICONS=icons,STATE=state),patch.object(m.os,'geteuid',return_value=1000),patch.object(m,'get',return_value="'Meowalina-Icons'"),patch.object(m,'setkey'),patch.object(m.shutil,'which',return_value=None):
                m.update_icons(args)
                self.assertFalse((icons/'old-marker').exists())
                self.assertTrue((icons/'scalable/apps/nemo.svg').is_file())
                self.assertTrue((state/'state.json').is_file())
                self.assertTrue(source.exists())
                # A broken alias must fail before replacing the active pack.
                (apps/'nemo.svg').unlink()
                with self.assertRaises((RuntimeError,FileNotFoundError)):m.update_icons(args)
                self.assertTrue((icons/'scalable/apps/nemo.svg').is_file())
    def test_symbol_import(self):
        import symbolic_icons as si
        import xml.etree.ElementTree as ET
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/'source';source.mkdir();theme=root/'theme';theme.mkdir()
            svg='<svg xmlns="http://www.w3.org/2000/svg" width="80px" height="60px"><g><path fill="black" d="M0 0L80 60"/></g></svg>'
            for name in si.MAPPING:(source/(name+'.svg')).write_text(svg)
            (theme/'index.theme').write_text('[Icon Theme]\nName=Test\nDirectories=scalable/apps\n')
            apps=theme/'scalable/apps';apps.mkdir(parents=True)
            (apps/'file-manager.svg').write_text('unchanged')
            count=si.apply_symbols(source,theme)
            self.assertGreater(count,100)
            dest=theme/'meowalina-symbols'
            for name in ('network-wireless-symbolic.svg','xsi-audio-volume-high-symbolic.svg','system-search-symbolic.svg'):
                tree=ET.parse(dest/name)
                self.assertEqual(tree.getroot().get('viewBox'),'0 0 16 16')
            self.assertEqual((apps/'file-manager.svg').read_text(),'unchanged')
            self.assertIn('Directories=meowalina-symbols,scalable/apps',(theme/'index.theme').read_text())
            with self.assertRaises(ValueError):si.normalize(b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>')
    def test_panel_states(self):
        import symbolic_icons as si
        import xml.etree.ElementTree as ET
        icons=si.panel_symbols()
        for level in range(0,101,10):
            for suffix in ('','-charging'):
                name=f'xsi-battery-level-{level}{suffix}-symbolic.svg'
                self.assertEqual(ET.fromstring(icons[name]).get('viewBox'),'0 0 16 16')
        self.assertNotEqual(icons['xsi-network-wireless-signal-weak-symbolic.svg'],icons['xsi-network-wireless-signal-excellent-symbolic.svg'])
        self.assertNotEqual(icons['xsi-battery-level-10-symbolic.svg'],icons['xsi-battery-level-100-symbolic.svg'])
    def test_panel_size_preserves_other_zones(self):
        import ast,json
        raw=repr(json.dumps([{'panelId':1,'left':22,'center':20,'right':24},{'panelId':2,'right':32}]))
        rows=json.loads(ast.literal_eval(m.panel_icon_sizes(raw,1)))
        self.assertEqual(rows,[{'panelId':1,'left':22,'center':20,'right':16},{'panelId':2,'right':32}])
    def test_lockscreen_presets_are_visual_only(self):
        import lockscreen
        for preset in lockscreen.PRESETS.values():
            self.assertTrue(set(preset)<=set(lockscreen.KEYS))
        self.assertFalse({'lock-enabled','lock-delay','custom-screensaver-command','idle-activation-enabled'}&set(lockscreen.KEYS))
    def test_exact_battery_fill_and_wifi_spacing(self):
        import symbolic_icons as si
        import xml.etree.ElementTree as ET
        ns={'s':si.SVG}
        icons=si.panel_symbols()
        for level in range(101):
            for suffix in ('','-charging'):
                name=f'meowalina-battery-{level}{suffix}-symbolic.svg'
                tree=ET.fromstring(icons[name])
                if level:
                    fill=tree.findall('.//s:rect',ns)[2]
                    self.assertAlmostEqual(float(fill.get('width')),10.1*level/100,places=3)
                else:
                    self.assertEqual(len(tree.findall('.//s:rect',ns)),2)
        wifi=ET.fromstring(icons['xsi-network-wireless-signal-excellent-symbolic.svg'])
        arcs=wifi.findall('.//s:path',ns)
        self.assertEqual(len(arcs),3)
        radii=[float(a.get('d').split(' A')[1].split()[0]) for a in arcs]
        self.assertEqual(radii,[3.5,6.5,9.5])
        self.assertTrue(all(b-a>1.2 for a,b in zip(radii,radii[1:])))
    def test_panel_icons_without_sf(self):
        import symbolic_icons as si
        with tempfile.TemporaryDirectory() as d:
            theme=Path(d)
            (theme/'index.theme').write_text('[Icon Theme]\nName=Test\nDirectories=scalable/apps\n')
            si.apply_symbols(None,theme)
            icons=theme/'meowalina-symbols'
            self.assertTrue((icons/'meowalina-battery-66-symbolic.svg').exists())
            self.assertFalse((icons/'meowalina-control-symbolic.svg').exists())
if __name__=='__main__': unittest.main()
