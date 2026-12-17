package dev.haeon;

import android.app.Activity;
import android.os.Bundle;
import android.opengl.GLSurfaceView;
import android.view.*;
import android.widget.*;
import android.media.MediaPlayer;
import java.io.*;
import java.util.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.*;
import javax.microedition.khronos.egl.EGLConfig;
import javax.microedition.khronos.opengles.GL10;

public final class Player extends Activity implements GLSurfaceView.Renderer {
    static { System.loadLibrary("haeon"); }
    static native String open(String root,String save);
    static native String draw(int w,int h,double dt,float x,float y,float p,float a,int buttons);
    static native String audio();
    static native void checkpoint();
    static native String endpoint();
    static native String upload();
    static native void accept(byte[] packet);
    private final ExecutorService transport=Executors.newSingleThreadExecutor();
    private String address="",profile;
    private boolean pending,received,reported,replay;
    private int generation;
    private long retryAt;

    private byte[] send(String remote,String token,String data) throws IOException {
        HttpURLConnection c=(HttpURLConnection)new URL(remote).openConnection();
        try{
            c.setConnectTimeout(5000);c.setReadTimeout(9000);
            c.setInstanceFollowRedirects(false);c.setDoOutput(true);c.setUseCaches(false);
            c.setRequestMethod("POST");
            c.setRequestProperty("Content-Type","application/json");
            c.setRequestProperty("X-Haeon-Profile",token);
            byte[] body=data.getBytes("UTF-8");
            c.setFixedLengthStreamingMode(body.length);
            try(OutputStream out=c.getOutputStream()){out.write(body);}
            int status=c.getResponseCode();
            if(status!=200)throw new IOException("HTTP "+status);
            try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                byte[] chunk=new byte[16384];int n;
                while((n=in.read(chunk))!=-1){
                    if(out.size()+n>8388608)throw new IOException("Oversized packet");
                    out.write(chunk,0,n);
                }
                return out.toByteArray();
            }
        }finally{c.disconnect();}
    }

    // Keep socket I/O off the render thread. Only that thread mutates the world.
    private void exchange(){
        if(address.isEmpty()||pending||System.nanoTime()<retryAt||transport.isShutdown())return;
        final String data=upload(),remote=address,token=profile;
        final int current=generation;
        pending=true;
        transport.execute(new Runnable(){public void run(){
            try{
                final byte[] raw=send(remote,token,data);
                surface.queueEvent(new Runnable(){public void run(){
                    if(current!=generation)return;
                    try{accept(raw);received=true;pending=false;retryAt=0;}
                    catch(Exception ex){fail(ex);}
                }});
            }catch(final IOException ex){
                surface.queueEvent(new Runnable(){public void run(){
                    if(current!=generation)return;
                    pending=false;retryAt=System.nanoTime()+1000000000L;
                    android.util.Log.w("Haeon","Server unavailable",ex);
                }});
            }
        }});
    }

    private GLSurfaceView surface;
    private TextView caption;
    private LinearLayout buttons;
    private int width,height,flags,left=-1,right=-1;
    private float x,y,ax,ay,rx,ry,pitch,yaw;
    private long previous;
    private String game,last="";
    private final List<MediaPlayer> playing=new ArrayList<>();
    private volatile boolean failed,racing,driftHeld;
    private final Map<String,MediaPlayer> engines=new HashMap<>();
    private final Map<String,Float> volumes=new HashMap<>();
    private int presented;

    private void copy(String asset,File dest) throws IOException {
        String[] names=getAssets().list(asset);
        if(names!=null && names.length>0){
            if(!dest.isDirectory() && !dest.mkdirs())throw new IOException("Cannot create asset folder");
            for(String name:names)copy(asset+"/"+name,new File(dest,name));
        }else{
            byte[] data=new byte[65536];
            try(InputStream in=getAssets().open(asset);OutputStream out=new FileOutputStream(dest)){
                int n;while((n=in.read(data))!=-1)out.write(data,0,n);
            }
        }
    }
    private void button(String text,final int mask){
        Button b=new Button(this);b.setText(text);b.setMinWidth(0);b.setMinimumWidth(0);
        if(racing && mask==1)b.setOnTouchListener(new View.OnTouchListener(){public boolean onTouch(View v,MotionEvent event){
            int action=event.getActionMasked();
            if(action==MotionEvent.ACTION_DOWN)driftHeld=true;
            if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_CANCEL)driftHeld=false;
            return true;
        }});
        b.setOnClickListener(new View.OnClickListener(){public void onClick(View v){synchronized(Player.this){flags|=mask;}}});
        buttons.addView(b);
    }
    private FrameLayout.LayoutParams layout(int g){
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(-2,-2,g);p.setMargins(25,30,25,28);return p;
    }
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().setSystemUiVisibility(5894);
        FrameLayout view=new FrameLayout(this);
        caption=new TextView(this);caption.setTextColor(0xfffff8d9);caption.setTextSize(18);
        caption.setShadowLayer(6,1,1,0xff000000);caption.setText("HAEON");
        view.addView(caption,layout(Gravity.START|Gravity.TOP));
        buttons=new LinearLayout(this);
        HorizontalScrollView scroll=new HorizontalScrollView(this);scroll.addView(buttons);
        view.addView(scroll,layout(Gravity.BOTTOM|Gravity.END));
        setContentView(view);
        final File dir=new File(getFilesDir(),"game-__REV__");
        game=dir.getAbsolutePath();
        new Thread(new Runnable(){public void run(){
            try{
                File stamp=new File(dir,".installed");
                if(!stamp.exists()){copy("game",dir);stamp.createNewFile();}
                runOnUiThread(new Runnable(){public void run(){start(view);}});
            }catch(Exception ex){fail(ex);}
        }}).start();
    }
    private void fail(Exception ex){
        failed=true; final String msg=ex.toString();
        runOnUiThread(new Runnable(){public void run(){caption.setText(msg);}});
    }
    private void start(FrameLayout view){
        if(isDestroyed()||isFinishing())return;
        surface=new GLSurfaceView(this);surface.setEGLContextClientVersion(3);
        surface.setEGLConfigChooser(8,8,8,8,24,0);surface.setPreserveEGLContextOnPause(true);
        surface.setRenderer(this);
        surface.setOnTouchListener(new View.OnTouchListener(){public boolean onTouch(View v,MotionEvent e){return input(e);}});
        view.addView(surface,0,new FrameLayout.LayoutParams(-1,-1));
        TextView pad=new TextView(this);pad.setText("   ◎   ");pad.setTextSize(48);pad.setTextColor(0xaaffffff);
        view.addView(pad,layout(Gravity.BOTTOM|Gravity.START));
    }
    private synchronized boolean input(MotionEvent e){
        int a=e.getActionMasked(),k=e.getActionIndex(),id=e.getPointerId(k);
        if(a==0||a==5){
            if(e.getX(k)<width*.46f){left=id;ax=e.getX(k);ay=e.getY(k);}
            else{right=id;rx=e.getX(k);ry=e.getY(k);if(racing)y=1;}
        }
        if(a==2)for(int j=0;j<e.getPointerCount();j++){
            float u=e.getX(j),v=e.getY(j);
            if(e.getPointerId(j)==left){
                float d=Math.max(height*.14f,(float)Math.hypot(u-ax,v-ay));x=(u-ax)/d;if(!racing)y=(ay-v)/d;
            }
            if(e.getPointerId(j)==right){
                if(racing){y=Math.max(-1f,Math.min(1f,1f+(ry-v)/(height*.09f)));continue;}
                pitch-=(v-ry)*100/height;yaw-=(u-rx)*100/height;rx=u;ry=v;
            }
        }
        if(a==1||a==6||a==3){if(left==id||a==3){left=-1;x=0;if(!racing)y=0;}if(right==id||a==3){right=-1;if(racing)y=0;}}
        return true;
    }
    public void onSurfaceCreated(GL10 gl,EGLConfig config){
        try{
            String bindings=open(game,new File(getFilesDir(),"save.json").getAbsolutePath());
            racing=bindings.startsWith("#");
            final String custom=racing?bindings.substring(1):bindings;
            address=endpoint();
            generation++;pending=received=false;
            replay=new File(game,"startup.json").isFile();
            if(!address.isEmpty()){
                android.content.SharedPreferences prefs=getSharedPreferences("profiles",MODE_PRIVATE);
                profile=prefs.getString(address,null);
                if(profile==null){
                    profile=(UUID.randomUUID().toString()+UUID.randomUUID().toString()).replace("-","");
                    prefs.edit().putString(address,profile).apply();
                }
            }
            final boolean offline=address.isEmpty();
            runOnUiThread(new Runnable(){public void run(){
                buttons.removeAllViews();if(offline)button("↺",4);button(racing?"RESET CAR":"USE",2);button(racing?"DRIFT":"JUMP",1);
                for(int j=0;j<custom.length();j++)button(racing&&custom.charAt(j)=='N'?"NITRO":custom.substring(j,j+1),8<<j);
            }});
            previous=System.nanoTime();
        }catch(Exception ex){fail(ex);}
    }
    public void onSurfaceChanged(GL10 gl,int w,int h){width=w;height=h;}
    private void sounds(String raw){
        try{
            JSONArray list=new JSONArray(raw);
            for(int j=0;j<list.length();j++){
                JSONObject s=list.getJSONObject(j);
                if(s.has("pitch")){
                    for(String key:engines.keySet()){
                        MediaPlayer engine=engines.get(key);
                        float v=volumes.get(key)*(float)s.optDouble(key,1);
                        engine.setVolume(v,v);
                        if(key.equals("motor")&&android.os.Build.VERSION.SDK_INT>=23&&engine.isPlaying())
                            engine.setPlaybackParams(engine.getPlaybackParams().setSpeed((float)s.getDouble("pitch")).setPitch((float)s.getDouble("pitch")));
                    }
                    continue;
                }
                MediaPlayer player=new MediaPlayer();
                player.setDataSource(game+"/"+s.getString("file"));player.setLooping(s.getBoolean("loop"));
                float volume=(float)Math.min(1,Math.pow(10,s.getDouble("db")/20));
                if(racing&&s.getBoolean("loop")){
                    String id=s.getString("id");
                    MediaPlayer old=engines.put(id,player);
                    if(old!=null){playing.remove(old);old.release();}
                    volumes.put(id,volume);
                    player.setVolume(0,0);
                }else player.setVolume(volume,volume);
                player.prepare();playing.add(player);
                player.setOnCompletionListener(new MediaPlayer.OnCompletionListener(){public void onCompletion(MediaPlayer m){playing.remove(m);m.release();}});
                player.start();
            }
        }catch(Exception e){android.util.Log.w("Haeon","Sound unavailable",e);}
    }
    public void onDrawFrame(GL10 gl){
        if(failed||height<1||width<1)return;
        try{
            float dx,dy,dp,da;int keys;
            synchronized(this){dx=x;dy=y;dp=pitch;da=yaw;keys=flags|(driftHeld?1:0);pitch=yaw=0;flags=0;}
            long now=System.nanoTime();
            String title=draw(width,height,(now-previous)*1e-9,dx,dy,dp,da,keys);
            exchange();
            final String message=retryAt!=0?"Reconnecting...":title;
            if(++presented>=3 && !reported && (replay||received)){
                reported=true;
                try(FileOutputStream out=new FileOutputStream(new File(getFilesDir(),"frame.ok"))){
                    out.write((width+"x"+height).getBytes("UTF-8"));
                }
            }
            previous=now;final String events=audio();
            if(!message.equals(last)||events.length()>2){
                last=message;runOnUiThread(new Runnable(){public void run(){caption.setText(message);if(events.length()>2)sounds(events);}});
            }
        }catch(Exception ex){fail(ex);}
    }
    @Override protected void onPause(){
        driftHeld=false;
        if(surface!=null){surface.queueEvent(new Runnable(){public void run(){try{checkpoint();}catch(Exception ex){fail(ex);}}});surface.onPause();}
        for(MediaPlayer m:playing)if(m.isPlaying())m.pause();
        super.onPause();
    }
    @Override protected void onResume(){super.onResume();if(surface!=null)surface.onResume();for(MediaPlayer m:playing)m.start();}
    @Override protected void onDestroy(){transport.shutdownNow();for(MediaPlayer m:playing)m.release();playing.clear();super.onDestroy();}
}
