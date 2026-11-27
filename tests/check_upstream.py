import urllib.request
import xml.etree.ElementTree as ET
checks=[
 ('https://raw.githubusercontent.com/linuxmint/cinnamon/6.6.0/data/org.cinnamon.gschema.xml','org.cinnamon',['panels-enabled','enabled-applets','panels-height','panels-autohide','next-applet-id']),
 ('https://raw.githubusercontent.com/zquestz/plank-reloaded/0.11.178/data/net.launchpad.plank.gschema.xml','net.launchpad.plank.dock.settings',['theme','position','alignment','icon-size','zoom-enabled','zoom-percent','pinned-only','current-workspace-only','hide-mode','gap-size'])]
checks.append(('https://raw.githubusercontent.com/linuxmint/cinnamon-desktop/6.6.0/schemas/org.cinnamon.desktop.screensaver.gschema.xml.in','org.cinnamon.desktop.screensaver',['font-time','font-date','font-message','time-format','date-format','default-message','use-custom-format','show-clock','floating-widgets','allow-media-control','show-album-art','show-info-panel','custom-screensaver-command']))
for url,schema,keys in checks:
    with urllib.request.urlopen(url,timeout=60) as response:root=ET.fromstring(response.read())
    node=next(x for x in root.iter('schema') if x.attrib['id']==schema)
    names={x.attrib['name'] for x in node.findall('key')}
    assert set(keys)<=names, (schema,set(keys)-names)
    print(schema,'keys verified')
