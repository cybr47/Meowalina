const Applet=imports.ui.applet;
const PopupMenu=imports.ui.popupMenu;
const Interfaces=imports.misc.interfaces;
const Cvc=imports.gi.Cvc;
const St=imports.gi.St;
const Util=imports.misc.util;
const Gio=imports.gi.Gio;
const GLib=imports.gi.GLib;
class Control extends Applet.IconApplet {
    constructor(metadata,orientation,height,id){
        super(orientation,height,id);
        this.alive=true;
        this.set_applet_icon_path(metadata.path+'/icon.svg');
        this.set_applet_tooltip('Control Centre');
        this.manager=new PopupMenu.PopupMenuManager(this);
        this.menu=new Applet.AppletPopupMenu(this,orientation);
        this.manager.addMenu(this.menu);
        this.menu.box.add_style_class_name('meowalina-control');
        this.title('Control Centre');
        this.radios = {};
        this.tileRow([['Wi-Fi','network-wireless-symbolic',()=>this.toggleRadio('wifi'),'wifi'],['Bluetooth','bluetooth-symbolic',()=>this.toggleRadio('bluetooth'),'bluetooth']]);
        this.tileRow([['Displays','video-display-symbolic',()=>this.open('display')],['Power','battery-symbolic',()=>this.open('power')]]);
        this.title('Display brightness');
        this.brightness=new PopupMenu.PopupSliderMenuItem(0.5);
        this.menu.addMenuItem(this.brightness);
        this.brightness.actor.hide();
        this.brightnessStatus=new PopupMenu.PopupMenuItem('Checking display backlight…',{reactive:false});
        this.menu.addMenuItem(this.brightnessStatus);
        this.brightness.connect('value-changed',(_,v)=>{
            if(this.proxy && this.backlight)
                this.proxy.SetPercentageRemote(Math.max(1,Math.round(v*100)),()=>{});
        });
        Interfaces.getDBusProxyAsync('org.cinnamon.SettingsDaemon.Power.Screen',(proxy,error)=>{
            if(!this.alive)return;
            if(error||!proxy){this.unavailable();return;}
            this.proxy=proxy;
            this.refreshBrightness();
        });
        this.title('Sound');
        this.volume=new PopupMenu.PopupSliderMenuItem(0.5);
        this.menu.addMenuItem(this.volume);
        this.volume.actor.hide();
        this.audioStatus=new PopupMenu.PopupMenuItem('Checking audio output…',{reactive:false});
        this.menu.addMenuItem(this.audioStatus);
        this.mute=new PopupMenu.PopupSwitchMenuItem('Mute output',false);
        this.menu.addMenuItem(this.mute);
        this.mute.actor.hide();
        this.mixer=new Cvc.MixerControl({name:'Meowalina Control Centre'});
        this.mixer.connect('state-changed',()=>this.refreshVolume());
        this.mixer.connect('active-output-update',()=>this.refreshVolume());
        this.volume.connect('value-changed',(_,v)=>{
            const sink=this.mixer.get_default_sink();
            if(sink){sink.volume=Math.round(v*this.mixer.get_vol_max_norm());sink.push_volume();}
        });
        this.mute.connect('toggled',(_,value)=>{
            const sink=this.mixer.get_default_sink();
            if(sink)sink.change_is_muted(value);
        });
        this.mixer.open();
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const settings=new PopupMenu.PopupMenuItem('System Settings…');
        settings.connect('activate',()=>this.open());
        this.menu.addMenuItem(settings);
        this.menu.connect('open-state-changed',(_,open)=>{
            if(open){this.refreshBrightness();this.refreshVolume();this.refreshRadio('wifi');this.refreshRadio('bluetooth');}
        });
    }
    title(label){
        const item=new PopupMenu.PopupMenuItem(label,{reactive:false});
        item.actor.add_style_class_name('meowalina-heading');
        this.menu.addMenuItem(item);
    }
    tileRow(tiles){
        const item=new PopupMenu.PopupBaseMenuItem({activate:false,hover:false});
        const row=new St.BoxLayout({style_class:'meowalina-tiles'});
        for(const [label,icon,fn,key] of tiles){
            const button=new St.Button({style_class:'meowalina-tile',can_focus:true,reactive:true,track_hover:true});
            const content=new St.BoxLayout({vertical:true,style_class:'meowalina-tile-content'});
            content.add_actor(new St.Icon({icon_name:icon,icon_type:St.IconType.SYMBOLIC,icon_size:21}));
            const text=new St.Label({text:label});
            content.add_actor(text);
            if(key){const status=new St.Label({text:'Checking…',style_class:'meowalina-tile-status'});content.add_actor(status);this.radios[key]={button,status,on:null,busy:false};}
            button.set_child(content);
            button.connect('clicked',fn);
            row.add_actor(button);
        }
        item.addActor(row,{span:-1,expand:true});
        this.menu.addMenuItem(item);
    }
    // Optional native command-line clients: no new packages are installed.
    // Use asynchronous subprocesses so opening the menu never blocks Cinnamon.
    run(args,done){
        try{
            const p=Gio.Subprocess.new(['env','LC_ALL=C',...args],Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_PIPE);
            p.communicate_utf8_async(null,null,(_,res)=>{
                if(!this.alive)return;
                try{
                    const [ok,out,err]=p.communicate_utf8_finish(res);
                    done(ok&&p.get_successful(),out||'');
                }catch(e){done(false,'');}
            });
        }catch(e){if(this.alive)done(false,'');}
    }
    radioState(key,on){
        if(!this.alive)return;
        const tile=this.radios[key];
        tile.on=on;tile.busy=false;
        tile.status.set_text(on===null?'Settings':on?'On':'Off');
        if(on)tile.button.add_style_pseudo_class('checked');
        else tile.button.remove_style_pseudo_class('checked');
    }
    refreshRadio(key){
        const tile=this.radios[key];
        if(!this.alive||!tile||tile.busy)return;
        tile.busy=true;
        if(key==='wifi'){
            this.run(['nmcli','--wait','3','-t','-f','TYPE','device','status'],(ok,out)=>{
                if(!ok||!out.split(/\r?\n/).includes('wifi')){this.radioState(key,null);return;}
                this.run(['nmcli','--wait','3','radio','wifi'],(ok,out)=>{
                    const v=out.trim();
                    this.radioState(key,ok&&['enabled','disabled'].includes(v)?v==='enabled':null);
                });
            });
        }else{
            this.run(['bluetoothctl','--timeout','3','show'],(ok,out)=>{
                const m=out.match(/Powered:\s*(yes|no)/);
                this.radioState(key,ok&&m?m[1]==='yes':null);
            });
        }
    }
    toggleRadio(key){
        const tile=this.radios[key];
        if(tile.busy)return;
        if(tile.on===null){this.open(key==='wifi'?'network':'bluetooth');return;}
        const value=tile.on?'off':'on';
        tile.busy=true;tile.status.set_text('Changing…');
        const args=key==='wifi'?['nmcli','--wait','3','radio','wifi',value]:['bluetoothctl','--timeout','3','power',value];
        this.run(args,(ok)=>{
            tile.busy=false;
            if(!ok){this.radioState(key,null);return;}
            this.refreshRadio(key);
        });
    }
    open(module){this.menu.close();Util.spawn(module?['cinnamon-settings',module]:['cinnamon-settings']);}
    unavailable(){
        this.backlight=false;this.brightness.actor.hide();
        this.brightnessStatus.label.set_text('No controllable backlight');
        this.brightnessStatus.actor.show();
    }
    refreshBrightness(){
        if(!this.proxy||!this.alive)return;
        this.proxy.GetPercentageRemote((value,error)=>{
            if(!this.alive)return;
            const percent=Number(value);
            if(error||!Number.isFinite(percent)||percent<0){this.unavailable();return;}
            this.backlight=true;this.brightnessStatus.actor.hide();this.brightness.actor.show();
            this.brightness.setValue(percent/100);
        });
    }
    refreshVolume(){
        if(!this.alive||!this.mixer)return;
        const sink=this.mixer.get_default_sink();
        if(!sink){this.volume.actor.hide();this.mute.actor.hide();this.audioStatus.label.set_text('No audio output');this.audioStatus.actor.show();return;}
        this.audioStatus.actor.hide();this.volume.actor.show();this.mute.actor.show();
        this.volume.setValue(sink.volume/this.mixer.get_vol_max_norm());
        this.mute.setToggleState(sink.is_muted);
    }
    on_applet_clicked(){this.menu.toggle();}
    on_applet_removed_from_panel(){this.alive=false;if(this.mixer)this.mixer.close();this.menu.destroy();}
}
function main(metadata,orientation,height,id){return new Control(metadata,orientation,height,id);}
