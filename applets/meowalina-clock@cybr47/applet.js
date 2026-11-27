const Applet=imports.ui.applet;
const GLib=imports.gi.GLib;
const Mainloop=imports.mainloop;
const PopupMenu=imports.ui.popupMenu;
const Util=imports.misc.util;
class Clock extends Applet.TextApplet {
    constructor(metadata,orientation,height,id){
        super(orientation,height,id);
        this.actor.add_style_class_name('meowalina-clock');
        this.manager=new PopupMenu.PopupMenuManager(this);
        this.menu=new Applet.AppletPopupMenu(this,orientation);
        this.manager.addMenu(this.menu);
        this.dateItem=new PopupMenu.PopupMenuItem('',{reactive:false});
        this.menu.addMenuItem(this.dateItem);
        const settings=new PopupMenu.PopupMenuItem('Date & Time Settings');
        settings.connect('activate',()=>Util.spawn(['cinnamon-settings','calendar']));
        this.menu.addMenuItem(settings);
        this.tick();
        this.timer=Mainloop.timeout_add_seconds(10,()=>{this.tick();return true;});
    }
    tick(){
        const now=GLib.DateTime.new_now_local();
        const hour=now.get_hour()%12||12;
        const minute=String(now.get_minute()).padStart(2,'0');
        this.set_applet_label(now.format('%a')+' '+hour+':'+minute+' '+(now.get_hour()<12?'AM':'PM'));
        const full=now.format('%A, %B %e, %Y');
        this.set_applet_tooltip(full);
        this.dateItem.label.set_text(full);
    }
    on_applet_clicked(){this.tick();this.menu.toggle();}
    on_applet_removed_from_panel(){if(this.timer)Mainloop.source_remove(this.timer);this.menu.destroy();}
}
function main(metadata,orientation,height,id){return new Clock(metadata,orientation,height,id);}
