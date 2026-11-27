const Applet=imports.ui.applet;
const PopupMenu=imports.ui.popupMenu;
const Gio=imports.gi.Gio;
const St=imports.gi.St;
const Clutter=imports.gi.Clutter;
const Mainloop=imports.mainloop;
class Search extends Applet.IconApplet {
    constructor(metadata,orientation,height,id){
        super(orientation,height,id);
        this.set_applet_icon_symbolic_name('system-search-symbolic');
        this.set_applet_tooltip('Spotlight — search applications');
        this.manager=new PopupMenu.PopupMenuManager(this);
        this.menu=new Applet.AppletPopupMenu(this,orientation);
        this.manager.addMenu(this.menu);
        this.menu.box.add_style_class_name('meowalina-spotlight');
        this.entry=new St.Entry({hint_text:'Search applications',style_class:'meowalina-search-entry',can_focus:true});
        this.menu.box.add(this.entry,{expand:false,x_fill:true});
        this.results=new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this.results);
        this.entry.clutter_text.connect('text-changed',()=>this.refresh());
        this.entry.clutter_text.connect('key-press-event',(_,ev)=>{
            if(ev.get_key_symbol()===Clutter.KEY_Return&&this.first){this.launch(this.first);return Clutter.EVENT_STOP;}
            return Clutter.EVENT_PROPAGATE;
        });
        this.menu.connect('open-state-changed',(_,open)=>{
            if(open){
                this.apps=Gio.AppInfo.get_all().filter(a=>a.should_show());
                this.entry.set_text('');this.refresh();
                this.focusTimer=Mainloop.idle_add(()=>{this.focusTimer=0;this.entry.grab_key_focus();return false;});
            }else{this.apps=[];if(this.focusTimer){Mainloop.source_remove(this.focusTimer);this.focusTimer=0;}}
        });
    }
    refresh(){
        this.results.removeAll();
        this.first=null;
        const q=this.entry.get_text().trim().toLocaleLowerCase();
        if(!q){this.results.addMenuItem(new PopupMenu.PopupMenuItem('Type an application name',{reactive:false}));return;}
        const matches=(this.apps||[]).filter(a=>(a.get_display_name()+' '+(a.get_description()||'')).toLocaleLowerCase().includes(q))
            .sort((a,b)=>Number(!a.get_display_name().toLocaleLowerCase().startsWith(q))-Number(!b.get_display_name().toLocaleLowerCase().startsWith(q))||a.get_display_name().localeCompare(b.get_display_name())).slice(0,8);
        this.first=matches[0]||null;
        for(const app of matches){
            const item=new PopupMenu.PopupMenuItem(app.get_display_name());
            item.connect('activate',()=>this.launch(app));
            this.results.addMenuItem(item);
        }
        if(!matches.length)this.results.addMenuItem(new PopupMenu.PopupMenuItem('No applications found',{reactive:false}));
    }
    launch(app){try{app.launch([],null);this.menu.close();}catch(e){global.logError(e);}}
    on_applet_clicked(){this.menu.toggle();}
    on_applet_removed_from_panel(){if(this.focusTimer)Mainloop.source_remove(this.focusTimer);this.menu.destroy();}
}
function main(metadata,orientation,height,id){return new Search(metadata,orientation,height,id);}
