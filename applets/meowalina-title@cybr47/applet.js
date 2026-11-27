const Applet = imports.ui.applet;
const Cinnamon = imports.gi.Cinnamon;
const PopupMenu = imports.ui.popupMenu;
const Util = imports.misc.util;
const GLib = imports.gi.GLib;
class Title extends Applet.TextApplet {
    constructor(metadata, orientation, height, id) {
        super(orientation,height,id);
        this.actor.add_style_class_name('meowalina-title');
        this.tracker = Cinnamon.WindowTracker.get_default();
        this.manager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this,orientation);
        this.manager.addMenu(this.menu);
        for (const [label,args] of [['Home',['nemo',GLib.get_home_dir()]],['Applications',['nemo','/usr/share/applications']],['System Settings',['cinnamon-settings']]]) {
            const item = new PopupMenu.PopupMenuItem(label);
            item.connect('activate',()=>Util.spawn(args));
            this.menu.addMenuItem(item);
        }
        this.signal = global.display.connect('notify::focus-window',()=>this.refresh());
        this.refresh();
    }
    refresh() {
        const win = global.display.focus_window;
        const app = win ? this.tracker.get_window_app(win) : null;
        const name = app ? app.get_name() : 'Finder';
        this.set_applet_label(['Nemo','Files','File Manager'].includes(name)?'Finder':name);
    }
    on_applet_clicked(){this.menu.toggle();}
    on_applet_removed_from_panel(){global.display.disconnect(this.signal);this.menu.destroy();}
}
function main(metadata,orientation,height,id){return new Title(metadata,orientation,height,id);}
