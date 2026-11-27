#!/usr/bin/python3
"""Native Cinnamon lock-screen preferences. No locker replacement or daemon."""
import json
import os
from pathlib import Path
import subprocess
import sys

SCHEMA='org.cinnamon.desktop.screensaver'
PRESETS={
    'Catalina': {'font-time':'Sans 48','font-date':'Sans 18','time-format':'%-I:%M %p','date-format':'%A, %B %-e','floating-widgets':False,'show-clock':True},
    'Modern macOS': {'font-time':'Sans 64','font-date':'Sans 20','time-format':'%-I:%M','date-format':'%A, %B %-e','floating-widgets':False,'show-clock':True},
    'Minimal': {'font-time':'Sans 40','font-date':'Sans 14','time-format':'%H:%M','date-format':'%a, %b %-e','floating-widgets':False,'show-clock':True},
}
STRING_KEYS=('font-time','font-date','time-format','date-format','font-message','default-message')
BOOL_KEYS=('use-custom-format','show-clock','floating-widgets','allow-media-control','show-album-art','show-info-panel')
KEYS=STRING_KEYS+BOOL_KEYS

def main():
    import gi
    gi.require_version('Gtk','3.0')
    from gi.repository import Gtk,Gio,GLib,Pango
    data=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))
    statefile=data/'meowalina/state.json'
    if not statefile.is_file(): raise RuntimeError('Install Meowalina first.')
    settings=Gio.Settings.new(SCHEMA)
    if settings.get_string('custom-screensaver-command'):
        raise RuntimeError('A custom locker is enabled. Switch to Cinnamon’s native screensaver first.')
    if not set(KEYS)<=set(settings.list_keys()):raise RuntimeError('Unsupported Cinnamon screensaver version.')
    window=Gtk.Window(title='Meowalina Lock Screen')
    window.set_default_size(560,660)
    window.connect('destroy',lambda *_: Gtk.main_quit() if Gtk.main_level() else None)
    outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,margin=16)
    window.add(outer)
    title=Gtk.Label(label='Lock Screen',xalign=0)
    title.get_style_context().add_class('title')
    outer.pack_start(title,False,False,0)
    desc=Gtk.Label(label='Customise the native Cinnamon lock screen. Authentication and automatic locking are unchanged.',xalign=0,wrap=True)
    outer.pack_start(desc,False,False,0)
    preview=Gtk.Label(label='',justify=Gtk.Justification.CENTER)
    preview.set_margin_top(10);preview.set_margin_bottom(10)
    frame=Gtk.Frame();frame.add(preview);outer.pack_start(frame,False,False,0)
    scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    outer.pack_start(scroll,True,True,0)
    grid=Gtk.Grid(column_spacing=16,row_spacing=8,margin=4)
    scroll.add(grid)
    widgets={}
    row=0
    def add(label,w):
        nonlocal row
        grid.attach(Gtk.Label(label=label,xalign=0),0,row,1,1)
        w.set_hexpand(True);grid.attach(w,1,row,1,1);row+=1
    preset=Gtk.ComboBoxText()
    for name in PRESETS:preset.append_text(name)
    add('Appearance preset',preset)
    for key,label in [('font-time','Clock font & size'),('font-date','Date font & size'),('font-message','Message font & size')]:
        w=Gtk.FontButton();w.set_font(settings.get_string(key));w.set_use_font(True);widgets[key]=w;add(label,w)
    for key,label in [('time-format','Time format'),('date-format','Date format'),('default-message','Lock screen message')]:
        w=Gtk.Entry();w.set_text(settings.get_string(key));widgets[key]=w;add(label,w)
    for key,label in [('use-custom-format','Use custom formats'),('show-clock','Clock on idle screen'),('floating-widgets','Move clock around'),('allow-media-control','Media controls'),('show-album-art','Album artwork'),('show-info-panel','Status / info panel')]:
        w=Gtk.Switch(active=settings.get_boolean(key),halign=Gtk.Align.END);widgets[key]=w;add(label,w)
    note=Gtk.Label(label='Preview shows typography only. Cinnamon controls clock position, white text, wallpaper and unlock layout. For a static clock, turn off Move clock around.',wrap=True,xalign=0)
    grid.attach(note,0,row,2,1)
    def values():
        return {k:(widgets[k].get_font() if k.startswith('font-') else widgets[k].get_text()) for k in STRING_KEYS}|{k:widgets[k].get_active() for k in BOOL_KEYS}
    def refresh(*_):
        v=values();now=GLib.DateTime.new_now_local()
        time=now.format(v['time-format'] if v['use-custom-format'] else '%H:%M') or 'Invalid format'
        date=now.format(v['date-format'] if v['use-custom-format'] else '%A, %B %-e') or 'Invalid format'
        def line(font,value):
            return '<span font_desc="%s">%s</span>'%(GLib.markup_escape_text(font,-1),GLib.markup_escape_text(value,-1))
        preview.set_markup(line(v['font-time'],time)+'\n'+line(v['font-date'],date))
    def choose(*_):
        name=preset.get_active_text()
        if not name:return
        v=PRESETS[name]|{'use-custom-format':True}
        # Prefer an installed SF family if available, without distributing fonts.
        try:
            families=subprocess.check_output(['fc-list','-f','%{family}\n'],text=True).splitlines()
            font=next((n for n in ('SF Pro Display','SF Pro Text','SF Pro','San Francisco') if any(n in f.split(',') for f in families)),'Sans')
        except (OSError,subprocess.CalledProcessError):font='Sans'
        for key,val in v.items():
            w=widgets[key]
            if key.startswith('font-'):w.set_font(val.replace('Sans',font,1))
            elif isinstance(val,bool):w.set_active(val)
            else:w.set_text(val)
        refresh()
    def error(message):
        dialog=Gtk.MessageDialog(transient_for=window,modal=True,message_type=Gtk.MessageType.ERROR,buttons=Gtk.ButtonsType.CLOSE,text=message)
        dialog.run();dialog.destroy()
    def apply(*_):
        v=values()
        # Native clock interpolates format strings into markup. Avoid markup injection
        # and pathological output; the message itself is escaped by Cinnamon.
        for k in ('time-format','date-format'):
            if len(v[k])>80 or any(c in v[k] for c in '<>&\n\r') or GLib.DateTime.new_now_local().format(v[k]) is None:
                error('Invalid date or time format.');return False
        for k in ('font-time','font-date','font-message'):
            desc=Pango.FontDescription.from_string(v[k])
            size=desc.get_size()/Pango.SCALE
            if not 6<=size<=100 or any(c in v[k] for c in '<>&"'):
                error('Choose a font size between 6 and 100.');return False
        try:
            state=json.loads(statefile.read_text())
            seen={(s,k) for s,k,_ in state['settings']}
            for k in KEYS:
                if not settings.is_writable(k):raise RuntimeError('Setting is not writable: '+k)
                if (SCHEMA,k) not in seen:
                    before=subprocess.check_output(['gsettings','get',SCHEMA,k],text=True).strip()
                    state['settings'].append([SCHEMA,k,before])
            tmp=statefile.with_suffix('.lock.tmp');tmp.write_text(json.dumps(state,indent=2));tmp.replace(statefile)
            settings.delay()
            for k,val in v.items():
                ok=settings.set_boolean(k,val) if isinstance(val,bool) else settings.set_string(k,val)
                if not ok:settings.revert();raise RuntimeError('Could not set '+k)
            settings.apply();Gio.Settings.sync()
            return True
        except Exception as exc:
            settings.revert();error(str(exc));return False
    buttons=Gtk.Box(spacing=8,halign=Gtk.Align.END)
    outer.pack_start(buttons,False,False,0)
    native=Gtk.Button(label='Native settings');native.connect('clicked',lambda *_:subprocess.Popen(['cinnamon-settings','screensaver']));buttons.pack_start(native,False,False,0)
    save=Gtk.Button(label='Apply');save.connect('clicked',apply);buttons.pack_start(save,False,False,0)
    lock=Gtk.Button(label='Apply & Lock')
    def test_lock(*_):
        if apply():
            # Explicit action only; never starts or replaces a locker.
            subprocess.Popen(['cinnamon-screensaver-command','--lock'])
    lock.connect('clicked',test_lock);buttons.pack_start(lock,False,False,0)
    preset.connect('changed',choose)
    for key,w in widgets.items():
        if key.startswith('font-'):w.connect('font-set',refresh)
        elif key in BOOL_KEYS:w.connect('notify::active',refresh)
        else:w.connect('changed',refresh)
    window.show_all();refresh()
    if '--check-ui' in sys.argv:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        window.destroy();return
    Gtk.main()

if __name__=='__main__':
    try:main()
    except Exception as exc:raise SystemExit(str(exc))
