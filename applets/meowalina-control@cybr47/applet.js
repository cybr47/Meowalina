const Applet=imports.ui.applet;
const PopupMenu=imports.ui.popupMenu;
const Interfaces=imports.misc.interfaces;
const Cvc=imports.gi.Cvc;
const St=imports.gi.St;
const Util=imports.misc.util;
const Gio=imports.gi.Gio;
const GLib=imports.gi.GLib;
const Pango=imports.gi.Pango;
const Mainloop=imports.mainloop;
// nmcli emits an active flag followed by the raw SSID (escaping disabled).
function activeSsid(output){
    const line=output.split(/\r?\n/).find(s=>s.startsWith('yes:'));
    return line ? line.slice(4) : '';
}
// Use the native applet's device tuple, not a second battery service or timer.
// The battery/UPS kind and charge state values come from UPower.
function batteryFile(device){
    if(!Array.isArray(device)||![2,3].includes(device[3]))return null;
    const percent=device[5],state=device[6];
    if(typeof percent!=='number'||!Number.isFinite(percent)||percent<0||percent>100||state===0)return null;
    const level=Math.round(percent);
    const charging=state===1||state===5;
    return 'meowalina-battery-'+level+(charging?'-charging':'')+'-symbolic.svg';
}
function wrapBattery(instance, root){
    const original=instance.showDeviceInPanel;
    if(typeof original!=='function')return null;
    const wrapped=function(device){
        const result=original.apply(this,arguments);
        try{
            const name=batteryFile(device);
            if(!name)return result;
            const path=GLib.build_filenamev([root,name]);
            if(!GLib.file_test(path,GLib.FileTest.IS_REGULAR))return result;
            const gicon=this._applet_icon&&this._applet_icon.gicon;
            if(!gicon||typeof gicon.get_file!=='function'||gicon.get_file().get_path()!==path)
                this.set_applet_icon_symbolic_path(path);
        }catch(e){global.logError(e);}
        return result;
    };
    instance.showDeviceInPanel=wrapped;
    return {instance,original,wrapped};
}
class Control extends Applet.IconApplet {
    constructor(metadata,orientation,height,id){
        super(orientation,height,id);
        this.alive=true;
        this.symbolRoot=GLib.build_filenamev([GLib.get_user_data_dir(),'icons','Meowalina-Icons','meowalina-symbols']);
        const sfControl=GLib.build_filenamev([this.symbolRoot,'meowalina-control-symbolic.svg']);
        if(GLib.file_test(sfControl,GLib.FileTest.IS_REGULAR))
            this.set_applet_icon_symbolic_path(sfControl);
        else this.set_applet_icon_symbolic_path(metadata.path+'/icon.svg');
        this.batteryHooks=[];
        this.batteryAttempts=0;
        this.batterySettingsId=global.settings.connect('changed::enabled-applets',()=>this.queueBatteryHooks());
        this.queueBatteryHooks();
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
        const settings=new PopupMenu.PopupMenuItem('System Settings');
        settings.connect('activate',()=>this.open());
        this.menu.addMenuItem(settings);
        const lockSettings=new PopupMenu.PopupMenuItem('Lock Screen Settings');
        lockSettings.connect('activate',()=>{this.menu.close();Util.spawn(['/usr/bin/python3',GLib.build_filenamev([GLib.get_user_data_dir(),'meowalina','lockscreen.py'])]);});
        this.menu.addMenuItem(lockSettings);
        this.menu.connect('open-state-changed',(_,open)=>{
            if(open){
                this.refreshBrightness();this.refreshVolume();this.refreshRadio('wifi');this.refreshRadio('bluetooth');
                if(!this.refreshTimer)this.refreshTimer=Mainloop.timeout_add_seconds(10,()=>{this.refreshRadio('wifi');this.refreshRadio('bluetooth');return true;});
            }else if(this.refreshTimer){Mainloop.source_remove(this.refreshTimer);this.refreshTimer=0;}
        });
    }
    title(label){
        const item=new PopupMenu.PopupMenuItem(label,{reactive:false});
        item.actor.add_style_class_name('meowalina-heading');
        this.menu.addMenuItem(item);
    }
    tileRow(tiles){
        // A direct full-width row avoids PopupBaseMenuItem's shared column widths.
        const row=new St.BoxLayout({style_class:'meowalina-tiles',x_expand:true});
        for(const [label,icon,fn,key] of tiles){
            const button=new St.Button({style_class:'meowalina-tile',can_focus:true,reactive:true,track_hover:true,x_expand:true});
            const content=new St.BoxLayout({vertical:true,style_class:'meowalina-tile-content'});
            const heading=new St.BoxLayout({style_class:'meowalina-tile-heading'});
            heading.add(new St.Icon({icon_name:icon,icon_type:St.IconType.SYMBOLIC,icon_size:18}),{y_align:St.Align.MIDDLE,y_fill:false});
            heading.add(new St.Label({text:label}),{y_align:St.Align.MIDDLE,y_fill:false});
            content.add(heading,{x_align:St.Align.MIDDLE,x_fill:false});
            if(key){
                const status=new St.Label({text:'Checking…',style_class:'meowalina-tile-status'});
                status.clutter_text.ellipsize=Pango.EllipsizeMode.END;
                status.clutter_text.single_line_mode=true;
                content.add(status,{x_align:St.Align.MIDDLE,x_fill:true});
                this.radios[key]={button,status,on:null,busy:false};
            }
            button.set_child(content);
            button.connect('clicked',fn);
            row.add(button,{expand:true,x_fill:true,y_fill:true});
        }
        this.menu.box.add(row,{expand:false,x_fill:true});
    }
    // Optional native command-line clients: no new packages are installed.
    // Use asynchronous subprocesses so opening the menu never blocks Cinnamon.
    run(args,done){
        try{
            const p=Gio.Subprocess.new(['env','LC_ALL=C',...args],Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_PIPE);
            const timer=Mainloop.timeout_add_seconds(6,()=>{try{p.force_exit();}catch(e){}return false;});
            p.communicate_utf8_async(null,null,(_,res)=>{
                try{Mainloop.source_remove(timer);}catch(e){}
                if(!this.alive)return;
                try{
                    const [ok,out,err]=p.communicate_utf8_finish(res);
                    done(ok&&p.get_successful(),out||'');
                }catch(e){done(false,'');}
            });
        }catch(e){if(this.alive)done(false,'');}
    }
    radioState(key,on,detail){
        if(!this.alive)return;
        const tile=this.radios[key];
        tile.on=on;tile.busy=false;
        tile.status.set_text(detail || (on===null?'Settings':on?'On':'Off'));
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
                    if(!ok||!['enabled','disabled'].includes(v)){this.radioState(key,null);return;}
                    if(v==='disabled'){this.radioState(key,false);return;}
                    this.run(['nmcli','--wait','3','-t','-e','no','-f','ACTIVE,SSID','device','wifi','list','--rescan','no'],(ok,out)=>{
                        this.radioState(key,true,(ok&&activeSsid(out))||'Not connected');
                    });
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
    queueBatteryHooks(){
        if(!this.alive)return;
        if(this.batteryTimer)Mainloop.source_remove(this.batteryTimer);
        this.batteryAttempts=0;
        // Allow applet manager to finish creating native instances first.
        this.batteryTimer=Mainloop.timeout_add_seconds(1,()=>{
            if(!this.alive){this.batteryTimer=0;return false;}
            const manager=imports.ui.appletManager;
            const instances=manager.getRunningInstancesForUuid('power@cinnamon.org');
            for(const h of this.batteryHooks.slice()){
                if(!instances.includes(h.instance)){
                    if(h.instance.showDeviceInPanel===h.wrapped)h.instance.showDeviceInPanel=h.original;
                    this.batteryHooks.splice(this.batteryHooks.indexOf(h),1);
                }
            }
            for(const instance of instances){
                if(this.batteryHooks.some(h=>h.instance===instance))continue;
                const h=wrapBattery(instance,this.symbolRoot);
                if(h){
                    this.batteryHooks.push(h);
                    // Repaint the current primary device once via the native refresh.
                    if(typeof instance._devicesChanged==='function')instance._devicesChanged();
                }
            }
            if(instances.length||++this.batteryAttempts>=5){this.batteryTimer=0;return false;}
            return true;
        });
    }
    removeBatteryHooks(){
        if(this.batteryTimer){Mainloop.source_remove(this.batteryTimer);this.batteryTimer=0;}
        if(this.batterySettingsId){global.settings.disconnect(this.batterySettingsId);this.batterySettingsId=0;}
        for(const h of this.batteryHooks){
            if(h.instance.showDeviceInPanel===h.wrapped){
                h.instance.showDeviceInPanel=h.original;
                try{
                    // Force the native applet to restore its icon on the next refresh.
                    h.instance.panel_icon_name='';
                    if(typeof h.instance._devicesChanged==='function')h.instance._devicesChanged();
                }catch(e){global.logError(e);}
            }
        }
        this.batteryHooks=[];
    }
    on_applet_clicked(){this.menu.toggle();}
    on_applet_removed_from_panel(){this.alive=false;this.removeBatteryHooks();if(this.refreshTimer)Mainloop.source_remove(this.refreshTimer);if(this.mixer)this.mixer.close();this.menu.destroy();}
}
function main(metadata,orientation,height,id){return new Control(metadata,orientation,height,id);}

