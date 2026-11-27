"""Import user-authorized SF SVGs into a Freedesktop symbolic icon theme."""
import configparser
import math
import re
from pathlib import Path
import xml.etree.ElementTree as ET

SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)
REV = '97cfe9934f0795e8d179bf88b966ad759afbc0b0'
MAPPING = {
    "wifi": "network-wireless network-wireless-connected network-wireless-signal-excellent",
    "wifi.slash": "network-wireless-disabled network-offline network-wireless-offline",
    "wifi.exclamationmark": "network-wireless-no-route network-wireless-acquiring",
    "speaker.fill": "audio-volume-low",
    "speaker.wave.1.fill": "audio-volume-medium",
    "speaker.wave.2.fill": "audio-volume-high",
    "speaker.wave.3.fill": "audio-volume-overamplified",
    "speaker.slash.fill": "audio-volume-muted",
    "battery.0percent": "battery-empty battery-level-0 battery-level-10",
    "battery.25percent": "battery-caution battery-low battery-level-20 battery-level-30",
    "battery.50percent": "battery-good battery-level-40 battery-level-50 battery-level-60",
    "battery.75percent": "battery-level-70 battery-level-80 battery-level-90",
    "battery.100percent": "battery-full battery battery-level-100",
    "battery.100percent.bolt": "battery-full-charged battery-level-100-charged battery-level-100-charging",
    "magnifyingglass": "system-search edit-find search",
    "gearshape": "preferences-system emblem-system settings",
    "sun.max": "display-brightness display-brightness-high keyboard-brightness",
    "trash": "user-trash edit-delete",
    "chevron.left": "go-previous",
    "chevron.right": "go-next",
    "chevron.up": "pan-up",
    "chevron.down": "pan-down",
    "arrow.left": "go-back",
    "arrow.right": "go-forward",
    "arrow.up": "go-up",
    "arrow.down": "go-down",
    "arrow.clockwise": "view-refresh",
    "xmark": "window-close dialog-close edit-clear",
    "plus": "list-add zoom-in",
    "minus": "list-remove zoom-out",
    "checkmark": "object-select emblem-ok",
    "ellipsis": "view-more",
    "line.3.horizontal": "open-menu application-menu",
    "list.bullet": "view-list view-list-details",
    "square.grid.2x2": "view-grid view-app-grid",
    "folder": "folder document-open",
    "house": "go-home user-home",
    "scissors": "edit-cut",
    "clipboard": "edit-paste",
    "pencil": "document-edit",
    "info.circle": "dialog-information",
    "exclamationmark.triangle": "dialog-warning dialog-error",
    "questionmark.circle": "dialog-question help-browser",
    "lock": "changes-prevent system-lock-screen network-vpn",
    "lock.open": "changes-allow",
    "person": "avatar-default system-users users",
    "power": "system-shutdown",
    "moon": "weather-clear-night",
    "bell": "preferences-system-notifications notification empty-notif low-notif normal-notif",
    "bell.slash": "notifications-disabled notification-disabled",
    "display": "video-display",
    "laptopcomputer": "computer",
    "network": "network-wired network-transmit-receive network-wired-acquiring",
    "globe": "network-workgroup internet-web-browser",
    "switch.2": "meowalina-control",
    "slider.horizontal.3": "preferences-system-symbols",
    "play.fill": "media-playback-start",
    "pause.fill": "media-playback-pause",
    "forward.fill": "media-skip-forward media-seek-forward",
    "backward.fill": "media-skip-backward media-seek-backward",
    "stop.fill": "media-playback-stop",
    "eject.fill": "media-eject",
    "star": "non-starred",
    "heart": "emblem-favorite",
    "eye": "view-reveal",
    "eye.slash": "view-conceal",
    "printer": "printer",
    "externaldrive": "drive-harddisk",
    "arrow.down.to.line": "document-save folder-download",
    "arrow.up.to.line": "document-send",
    "square.and.arrow.up": "document-export",
    "arrow.up.right.square": "window-new",
    "antenna.radiowaves.left.and.right": "network-cellular-connected network-cellular-signal-excellent"
}

def normalize(data):
    """Fit the source canvas inside 16px without distorting its proportions."""
    root = ET.fromstring(data)
    if root.tag != '{'+SVG+'}svg':
        raise ValueError('Expected SVG')
    allowed = {'svg','g','path'}
    for element in root.iter():
        if element.tag.split('}')[-1] not in allowed:
            raise ValueError('Unexpected SVG element')
        for key in element.attrib:
            if key.startswith('{') or key.lower().startswith('on') or key in ('href','style'):
                raise ValueError('Unexpected SVG attribute')
        for key in ('fill','stroke'):
            if element.get(key) not in (None,'none'):
                element.set(key,'#2e3436')
    def dimension(key):
        value = root.attrib[key].removesuffix('px')
        value = float(value)
        if not math.isfinite(value) or value <= 0: raise ValueError('Invalid dimension')
        return value
    w,h=dimension('width'),dimension('height')
    scale=14/max(w,h)
    result=ET.Element('{'+SVG+'}svg',{'width':'16','height':'16','viewBox':'0 0 16 16'})
    group=ET.SubElement(result,'{'+SVG+'}g',{'transform':f'translate({(16-w*scale)/2:.6f},{(16-h*scale)/2:.6f}) scale({scale:.8f})'})
    for child in root: group.append(child)
    return ET.tostring(result,encoding='utf-8',xml_declaration=True)


def panel_symbols():
    """Native applets need every signal/charging state, not only full icons."""
    out={}
    def svg(body):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16"><g fill="#2e3436">'+body+'</g></svg>').encode()
    def add(name, body):
        for prefix in ('','xsi-'):
            out[prefix+name+'-symbolic.svg']=svg(body)
    for level in range(0,101,10):
        for charge in (False,True):
            body='<rect x=".7" y="4.4" width="13" height="7.2" rx="2" fill="none" stroke="#2e3436" stroke-width="1.1"/><rect x="14.5" y="6.5" width="1" height="3" rx=".45"/>'
            if charge:
                # Keep the percentage readable beneath the lightning mark.
                if level:body+=f'<rect x="2.1" y="5.8" width="{10.2*level/100:.2f}" height="4.4" rx=".7" opacity=".45"/>'
                body+='<path d="M8.7 3.3 5 8.6h2.7l-.5 4.1 4-5.8H8.3z"/>'
            elif level:
                body+=f'<rect x="2.1" y="5.8" width="{10.2*level/100:.2f}" height="4.4" rx=".7"/>'
            add(f'battery-level-{level}'+('-charging' if charge else ''),body)
            if level==100 and charge:add('battery-level-100-charged',body)
            if not charge:
                for name,percent in {'battery-empty':0,'battery-caution':10,'battery-low':20,'battery-good':60,'battery-full':100,'battery':100}.items():
                    if level==percent:add(name,body)
            elif level in (0,10,20,60,100):
                name={0:'empty',10:'caution',20:'low',60:'good',100:'full'}[level]
                add('battery-'+name+'-charging',body)
    add('battery-ac','<path d="M9 1.5 3.6 8.5H7l-.5 6 5.9-8H9.1z"/>')
    add('battery-missing','<rect x=".7" y="4.4" width="13" height="7.2" rx="2" fill="none" stroke="#2e3436" stroke-width="1.1"/><path d="M5.4 6.2 9 9.8m0-3.6L5.4 9.8" stroke="#2e3436" stroke-width="1.2"/>')
    # Draw a separate Wi-Fi state for each real signal level; inactive arcs are dim.
    for name,n in [('none',0),('weak',1),('ok',2),('good',3),('excellent',4)]:
        parts=['<circle cx="8" cy="12.8" r="1.05" opacity="%s"/>' % ('1' if n else '.28')]
        for index,d in enumerate(('M5.4 10.1 Q8 7.6 10.6 10.1','M3.2 7.8 Q8 3.6 12.8 7.8','M1.2 5.4 Q8 -.4 14.8 5.4'),2):
            parts.append(f'<path d="{d}" fill="none" stroke="#2e3436" stroke-width="1.45" stroke-linecap="round" opacity="{1 if n>=index else .28}"/>')
        add('network-wireless-signal-'+name,''.join(parts))
    for name in ('bluetooth','bluetooth-active'):
        add(name,'<path d="M7.7 1.3v13.4l4-3.7-7.5-6.8m3.5-2.9 4 3.7-7.5 6.8" stroke="#2e3436" stroke-width="1.35" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    add('bluetooth-disabled','<path d="M7.7 1.3v13.4l4-3.7-7.5-6.8m3.5-2.9 4 3.7-7.5 6.8" stroke="#2e3436" stroke-width="1.35" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity=".4"/><path d="M2 2l12 12" stroke="#2e3436" stroke-width="1.3"/>')
    return out

def apply_symbols(source, theme):
    source=Path(source)
    if (source/'symbols').is_dir():source=source/'symbols'
    theme=Path(theme)
    prepared={}
    for name, aliases in MAPPING.items():
        content=normalize((source/(name+'.svg')).read_bytes())
        for alias in aliases.split():
            prepared[alias+'-symbolic.svg']=content
            # Cinnamon's built-in applets use xsi- prefixed symbolic names.
            prepared['xsi-'+alias+'-symbolic.svg']=content
    prepared.update(panel_symbols())
    directory='meowalina-symbols'
    target=theme/directory
    target.mkdir(exist_ok=True)
    for name, content in prepared.items():
        (target/name).write_bytes(content)
        # XApp/St may request a bare xsi name rather than a symbolic suffix.
        # Keep these aliases monochrome; do not overwrite colourful app icons.
        if name.startswith('xsi-'):
            (target/name.replace('-symbolic.svg','.svg')).write_bytes(content)
    # Override existing matching symbolic assets too, including HiDPI variants.
    # Never touch coloured application icons or follow symlinked directories.
    for folder in (theme/'symbolic',theme/'symbolic@2x'):
        if not folder.is_dir() or folder.is_symlink():continue
        for path in folder.rglob('*'):
            if path.name not in prepared or not path.parent.resolve().is_relative_to(theme.resolve()):continue
            if path.is_symlink() or path.is_file():
                path.unlink();path.write_bytes(prepared[path.name])
    index=theme/'index.theme'
    cp=configparser.ConfigParser(interpolation=None,strict=False)
    cp.optionxform=str
    cp.read(index)
    section=cp['Icon Theme']
    section['Directories']=','.join(dict.fromkeys([directory]+section.get('Directories','').split(','))).rstrip(',')
    cp[directory]={'Size':'16','Type':'Scalable','MinSize':'8','MaxSize':'512','Context':'Actions'}
    with index.open('w') as f:cp.write(f,space_around_delimiters=False)
    return len(prepared)
