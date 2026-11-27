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
    "battery.100percent.bolt": "battery-charging battery-full-charged battery-level-100-charged battery-level-100-charging battery-good-charging battery-low-charging battery-caution-charging battery-empty-charging",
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
    "bell": "preferences-system-notifications notification",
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
    "star": "starred non-starred",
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
    directory='meowalina-symbols'
    target=theme/directory
    target.mkdir(exist_ok=True)
    for name, content in prepared.items():
        (target/name).write_bytes(content)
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
