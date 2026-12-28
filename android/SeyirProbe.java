package tr.seyir.check;

import android.content.Context;
import android.media.MediaPlayer;
import android.graphics.SurfaceTexture;
import android.view.Surface;
import android.os.Environment;
import com.lagradost.cloudstream3.plugins.Plugin;
import java.io.*;
import java.net.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONObject;
import org.json.JSONArray;
import kotlin.Unit;
import kotlin.ResultKt;
import kotlin.coroutines.*;
import kotlin.coroutines.intrinsics.IntrinsicsKt;
import kotlin.jvm.functions.Function1;

/** CloudStream v4.9.1. Runs only in an empty CI emulator, never in the published catalogue. */
public final class SeyirProbe extends Plugin {
    static final String API="com.lagradost.cloudstream3.";
    static final File DIR=new File(Environment.getExternalStorageDirectory(),"Cloudstream3");
    static Context app;
    static final Object IO=new Object();
    static final String OK="ok", FAIL="fail", NA="unknown", HOLD="review";
    static final int STEP=12;
    static final AtomicBoolean STARTED=new AtomicBoolean(false);
    static Class<?> type(String suffix) throws Exception { return Class.forName(API+suffix); }
    static Object singleton(String n) throws Exception { return type(n).getField("INSTANCE").get(null); }
    static Object prop(Object o,String key) throws Exception {
        if(o==null) return null;
        return o.getClass().getMethod("get"+key).invoke(o);
    }
    static Object apiProp(Object api,String key) throws Exception {
        return type("MainAPI").getMethod("get"+key).invoke(api);
    }
    static String str(Object s){return s instanceof String ? (String)s : "";}
    static List<?> list(Object o){return o instanceof List ? (List<?>)o : Collections.emptyList();}
    static final class Wait implements Continuation<Object> {
        final CountDownLatch latch=new CountDownLatch(1);
        volatile Object value;
        public CoroutineContext getContext(){return EmptyCoroutineContext.INSTANCE;}
        public void resumeWith(Object x){value=x;latch.countDown();}
    }
    static Object suspendCall(Object provider,String name,Class<?>[] types,Object... args)throws Exception{
        Class<?>[] params=Arrays.copyOf(types,types.length+1);
        params[types.length]=Continuation.class;
        Wait w=new Wait();
        Object[] input=Arrays.copyOf(args,args.length+1);
        input[args.length]=w;
        Object out=type("MainAPI").getMethod(name,params).invoke(provider,input);
        if(out!=IntrinsicsKt.getCOROUTINE_SUSPENDED()) return out;
        if(!w.latch.await(STEP,TimeUnit.SECONDS))throw new TimeoutException();
        ResultKt.throwOnFailure(w.value);
        return w.value;
    }
    static String domain(String url){
        try{
            URI u=new URI(url);
            String h=u.getHost();
            if(h==null || !"https".equalsIgnoreCase(u.getScheme()) || u.getUserInfo()!=null ||
                (u.getPort()!=-1 && u.getPort()!=443))return "";
            h=h.toLowerCase(Locale.ROOT).replaceFirst("^www\\.","");
            if(h.length()>190||!h.matches("[a-z0-9.-]+\\.[a-z]{2,24}") ||
               h.contains("xn--")||h.contains("..")||h.endsWith(".local")||
               h.endsWith(".internal")||h.endsWith(".lan")||
               h.replaceAll("[.-]","").matches(".*inat(box|tv).*"))return "";
            return h;
        }catch(Exception ignored){return "";}
    }
    static boolean external(String s){
        try{
            if(domain(s).isEmpty())return false;
            InetAddress[] addresses=InetAddress.getAllByName(new URI(s).getHost());
            for(InetAddress a:addresses){
                if(a.isAnyLocalAddress()||a.isLoopbackAddress()||a.isSiteLocalAddress()||
                   a.isLinkLocalAddress()||a.isMulticastAddress())return false;
                byte[] b=a.getAddress();
                if((b.length==16&&(b[0]&254)==252)||
                  (b.length==4&&(b[0]&255)==100&&(b[1]&192)==64))return false;
            }
            return addresses.length>0;
        }catch(Exception ignored){return false;}
    }
    static void write(File file,String line,boolean append)throws Exception {
        synchronized(IO){
            try(FileOutputStream f=new FileOutputStream(file,append)){
                f.write((line+"\n").getBytes("UTF-8"));
            }
        }
    }
    static class Result {
        final String id; final String hash; final String pinned;
        final List<String> route=new ArrayList<>();
        final boolean series,movie;
        volatile String host="",next="",site=NA,search=NA,detail=NA,video=NA,reason="provider_missing";
        volatile int tried=0;
        volatile String player="";
        Result(String name,JSONObject plan)throws Exception{
            id=name; hash=plan.getString("hash");pinned=plan.optString("host","");
            series=plan.optBoolean("series",false);
            movie=plan.optBoolean("movie",false);
            JSONArray path=plan.optJSONArray("route");
            if(path!=null)for(int i=0;i<path.length();i++)route.add(path.getString(i));
        }
        void hold(String h){reason="domain"; next=h;video=HOLD;}
        void emit() throws Exception {
            JSONObject x=new JSONObject().put("id",id).put("hash",hash).put("host",host)
                .put("redirect",next).put("site",site).put("search",search).put("detail",detail)
                .put("video",video).put("reason",reason).put("tried",tried).put("player",player);
            write(new File(DIR,"results.ndjson"),x.toString(),true);
        }
    }
    static void homepage(String url,Result r){
        HttpsURLConnection c=null;
        try{
            if(!external(url))return;
            c=(HttpsURLConnection)new URL(url).openConnection();
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(3500);c.setReadTimeout(3500);
            c.setRequestMethod("GET");
            int code=c.getResponseCode();
            if(code>=300&&code<400){
                String dest=new URL(new URL(url),c.getHeaderField("Location")).toString();
                String dst=domain(dest);
                if(!dst.equals(r.host)){
                    // Only a forward step along this provider's checked HTTPS migration.
                    if(!r.route.contains(r.host)||r.route.indexOf(dst)<=r.route.indexOf(r.host))
                        r.hold(dst);
                }
            }else if(code>=200&&code<300)r.site=OK;
            else if(code==404||code==410||code>=500)r.site=FAIL;
        }catch(Exception ignored){}finally{if(c!=null)c.disconnect();}
    }

    // A decoded first VIDEO frame is required. Neither an HTTP 200 nor onPrepared is sufficient.
    static boolean render(String uri,Map<String,String> headers)throws Exception{
        SurfaceTexture tex=new SurfaceTexture(false);
        Surface surface=new Surface(tex);
        MediaPlayer p=new MediaPlayer();
        CountDownLatch event=new CountDownLatch(1);
        AtomicBoolean played=new AtomicBoolean(false);
        try{
            p.setVolume(0f,0f);
            p.setSurface(surface);
            p.setOnErrorListener((mp,w,e)->{event.countDown();return true;});
            p.setOnInfoListener((mp,w,e)->{
                if(w==MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START){
                    played.set(true);event.countDown();
                }
                return false;
            });
            p.setOnPreparedListener(mp->{try{mp.start();}catch(RuntimeException ignored){event.countDown();}});
            p.setDataSource(app,android.net.Uri.parse(uri),headers);
            p.prepareAsync();
            return event.await(17,TimeUnit.SECONDS)&&played.get();
        }finally{
            p.setOnPreparedListener(null);p.setOnErrorListener(null);p.setOnInfoListener(null);
            p.release();surface.release();tex.release();
        }
    }
    // Use the Media3 bundled with CloudStream. No extra codec, CDM or plugin is installed.
    static Class<?> media(String name)throws ClassNotFoundException{
        return Class.forName("androidx.media3."+name);
    }
    static boolean renderMedia3(String uri,Map<String,String> headers,boolean hls)throws InterruptedException{
        android.os.Handler ui=new android.os.Handler(android.os.Looper.getMainLooper());
        CountDownLatch done=new CountDownLatch(1);
        AtomicBoolean frame=new AtomicBoolean(false),closed=new AtomicBoolean(false);
        AtomicReference<Object> active=new AtomicReference<>();
        AtomicReference<SurfaceTexture> texture=new AtomicReference<>();
        AtomicReference<Surface> screen=new AtomicReference<>();
        ui.post(()->{
            if(closed.get())return;
            try{
                Class<?> player=media("common.Player"),listener=media("common.Player$Listener");
                Class<?> http=media("datasource.DefaultHttpDataSource$Factory");
                Object data=http.getConstructor().newInstance();
                http.getMethod("setDefaultRequestProperties",Map.class).invoke(data,headers);
                Class<?> source=media("exoplayer.source.DefaultMediaSourceFactory");
                Object factory=source.getConstructor(media("datasource.DataSource$Factory")).newInstance(data);
                Class<?> builder=media("exoplayer.ExoPlayer$Builder");
                Object instance=builder.getConstructor(Context.class,media("exoplayer.source.MediaSource$Factory"))
                        .newInstance(app,factory);
                Object exo=builder.getMethod("build").invoke(instance);
                active.set(exo);
                Object callback=java.lang.reflect.Proxy.newProxyInstance(listener.getClassLoader(),
                    new Class<?>[]{listener},(p,m,a)->{
                        switch(m.getName()){
                            case "hashCode":return System.identityHashCode(p);
                            case "equals":return p==a[0];
                            case "toString":return "SeyirListener";
                            case "onRenderedFirstFrame":if(!closed.get())frame.set(true);done.countDown();break;
                            case "onPlayerError":done.countDown();break;
                        }
                        return null;
                    });
                player.getMethod("addListener",listener).invoke(exo,callback);
                player.getMethod("setVolume",float.class).invoke(exo,0f);
                texture.set(new SurfaceTexture(false));
                screen.set(new Surface(texture.get()));
                player.getMethod("setVideoSurface",Surface.class).invoke(exo,screen.get());
                Class<?> item=media("common.MediaItem$Builder");
                Object b=item.getConstructor().newInstance();
                item.getMethod("setUri",String.class).invoke(b,uri);
                if(hls)item.getMethod("setMimeType",String.class).invoke(b,"application/x-mpegURL");
                player.getMethod("setMediaItem",media("common.MediaItem")).invoke(exo,item.getMethod("build").invoke(b));
                player.getMethod("setPlayWhenReady",boolean.class).invoke(exo,true);
                player.getMethod("prepare").invoke(exo);
            }catch(Exception|LinkageError e){done.countDown();}
        });
        try{
            return done.await(12,TimeUnit.SECONDS)&&frame.get();
        }finally{
            closed.set(true);
            ui.post(()->{
                try{
                    if(active.get()!=null)media("common.Player").getMethod("release").invoke(active.get());
                }catch(Exception|LinkageError ignored){}
                if(screen.get()!=null)screen.get().release();
                if(texture.get()!=null)texture.get().release();
            });
        }
    }
    static String content(Object x,int sample) throws Exception{
        if(x==null)return "";
        if(type("MovieLoadResponse").isInstance(x)||type("LiveStreamLoadResponse").isInstance(x))
            return str(prop(x,"DataUrl"));
        Object parts=prop(x,"Episodes");
        Collection<?> lists=parts instanceof Map?((Map<?,?>)parts).values():Collections.singletonList(parts);
        for(Object group:lists){
            List<?> episodes=list(group);
            int size=episodes.size();
            if(size==0)continue;
            // Alternate between recent episodes and the beginning of a series.
            int start=sample<0?0:(sample%3==0?0:size-1-sample%Math.min(3,size));
            for(int i=0;i<Math.min(12,size);i++){
                String s=str(prop(episodes.get((start+i)%size),"Data"));
                if(!s.isEmpty())return s;
            }
        }
        return "";
    }
    static String item(Object o,String name)throws Exception{
        return str(type("SearchResponse").getMethod("get"+name).invoke(o));
    }
    static boolean review(Object api,Result r)throws Exception{
        String url=str(apiProp(api,"MainUrl")), h=domain(url);
        if(!r.route.isEmpty()){
            if(!r.route.contains(h)){r.hold(h);return true;}
            r.host=h;
            return false;
        }
        if(!r.host.isEmpty()&&!r.host.equals(h)){r.hold(h);return true;}
        if(!r.pinned.isEmpty()&&!r.pinned.equals(h)){r.hold(h);return true;}
        if(!url.isEmpty()&&!url.equals("NONE")&&h.isEmpty()){r.hold("");return true;}
        if(!h.isEmpty())r.host=h;
        return false;
    }
    static void runProvider(Object api,Result r,boolean live)throws Exception{
        if(review(api,r))return;
        r.reason="site";
        if(!r.host.isEmpty())homepage(str(apiProp(api,"MainUrl")),r);
        if(HOLD.equals(r.video))return;
        List<Object> home=new ArrayList<>(), hits=new ArrayList<>();
        boolean homeAnswered=false,searchAnswered=false;
        try{
            if(Boolean.TRUE.equals(apiProp(api,"HasMainPage"))){
                int sections=0;
                for(Object md:list(apiProp(api,"MainPage"))){
                    if(++sections>((r.series||r.movie)?3:1))break;
                    try{
                        Class<?> req=type("MainPageRequest");
                        Object request=req.getConstructor(String.class,String.class,boolean.class)
                                .newInstance(prop(md,"Name"),prop(md,"Data"),prop(md,"HorizontalImages"));
                        Object page=suspendCall(api,"getMainPage",new Class[]{int.class,req},1,request);
                        homeAnswered|=page!=null;
                        for(Object row:list(prop(page,"Items")))home.addAll(list(prop(row,"List")));
                    }catch(Exception ignored){}
                    if(review(api,r))return;
                    if(!home.isEmpty()){r.site=OK;break;}
                }
            }
        }catch(Exception ignored){}
        if(review(api,r))return;
        r.reason="search";
        String term=live?"TRT":r.series?"Aşk":"a";
        if(!home.isEmpty()){
            String title=item(home.get(0),"Name").trim();
            if(!title.isEmpty())term=title.substring(0,Math.min(45,title.length()));
        }
        // Short generic queries can return empty lists even when title search works.
        String[] queries=new String[]{term};
        if(home.isEmpty()){
            if(r.series)queries=r.id.toLowerCase(Locale.ROOT).contains("dizibox")
                ?new String[]{"Sherlock","Dark","Breaking Bad"}:new String[]{term,"The","Sherlock"};
            else if(r.movie)queries=new String[]{"Matrix","Inception","Aşk"};
        }
        for(String q:queries){
            try{
                Object found=suspendCall(api,"search",new Class[]{String.class,int.class},q,1);
                searchAnswered|=found!=null;
                hits.addAll(list(prop(found,"Items")));
                if(searchAnswered)r.search=hits.isEmpty()?FAIL:OK;
            }catch(Exception ignored){}
            if(review(api,r))return;
            if(!hits.isEmpty())break;
        }
        if(review(api,r))return;
        if(live){
            List<Object> mix=new ArrayList<>(home);mix.addAll(hits);hits=mix;
            // A mixed provider must actually return a live item, not a movie.
            hits.sort(Comparator.comparingInt(x->{
                try{return "Live".equals(String.valueOf(prop(x,"Type")))?0:1;}catch(Exception e){return 2;}
            }));
        }else{
            hits.addAll(home);
            if(r.series||r.movie)hits.sort(Comparator.comparingInt(x->{
                try{
                    String kind=String.valueOf(type("SearchResponse").getMethod("getType").invoke(x));
                    if(r.movie)return "Movie".equals(kind)?0:1;
                    return ("TvSeries".equals(kind)||"AsianDrama".equals(kind))?0:1;
                }catch(Exception e){return 2;}
            }));
        }
        if(hits.isEmpty()){
            r.reason="no_result";
            if(homeAnswered||searchAnswered||FAIL.equals(r.site))r.video=FAIL;
            return;
        }
        int sample=(int)(System.currentTimeMillis()/21600000L);
        if((r.series||r.movie)&&hits.size()>2){
            // Rotate within the requested content type.
            int top=0;
            for(Object hit:hits){
                try{
                    Object t=type("SearchResponse").getMethod("getType").invoke(hit);
                    if(r.movie?!"Movie".equals(String.valueOf(t)):
                       !("TvSeries".equals(String.valueOf(t))||"AsianDrama".equals(String.valueOf(t))))break;
                    if(++top>=6)break;
                }catch(Exception e){break;}
            }
            if(top>1)Collections.rotate(hits.subList(0,top),-(sample%top));
        }
        int n=0; boolean noLinks=false, noDetails=false;
        Set<String> seen=new HashSet<>(),testedLinks=new HashSet<>();
        for(Object choice:hits){
            if(Thread.currentThread().isInterrupted())return;
            String itemUrl=item(choice,"Url");
            if(itemUrl.isEmpty()||!seen.add(itemUrl))continue;
            if(++n>2)break;
            try{
                r.reason="detail";
                Object loaded=suspendCall(api,"load",new Class[]{String.class},itemUrl);
                if(review(api,r))return;
                if(r.series&&loaded!=null&&!type("TvSeriesLoadResponse").isInstance(loaded)
                    &&!type("AnimeLoadResponse").isInstance(loaded)){r.reason="no_result";continue;}
                if(r.movie&&loaded!=null&&!type("MovieLoadResponse").isInstance(loaded)){
                    r.reason="no_result";continue;
                }
                if(live&&loaded!=null&&!type("LiveStreamLoadResponse").isInstance(loaded)
                    &&!"Live".equals(String.valueOf(prop(loaded,"Type")))){r.reason="no_live";continue;}
                String token=content(loaded,r.series?sample+n:-1);
                if(token.isEmpty()){noDetails=true;continue;}
                r.detail=OK;r.reason="links";
                List<Object> links=new CopyOnWriteArrayList<>();
                Function1<Object,Unit> captions=x->Unit.INSTANCE;
                Function1<Object,Unit> handler=x->{if(x!=null&&links.size()<6)links.add(x);return Unit.INSTANCE;};
                suspendCall(api,"loadLinks",new Class[]{String.class,boolean.class,Function1.class,Function1.class},
                    token,false,captions,handler);
                if(review(api,r))return;
                if(links.isEmpty())noLinks=true;
                int before=r.tried;
                for(Object link:links){
                    if(r.tried>=2)break;
                    if((r.series||r.movie)&&n==1&&hits.size()>1&&r.tried>before)break;
                    String format=String.valueOf(prop(link,"Type"));
                    String u=str(prop(link,"Url"));
                    if(!testedLinks.add(u))continue;
                    if(type("utils.DrmExtractorLink").isInstance(link)||
                       !("M3U8".equals(format)||"VIDEO".equals(format))||!external(u)){
                        r.reason="unsupported";continue;
                    }
                    Map<String,String> h=new HashMap<>();
                    for(Map.Entry<?,?> e:((Map<?,?>)prop(link,"AllHeaders")).entrySet()){
                        String key=str(e.getKey()), value=str(e.getValue());
                        if(("Referer".equalsIgnoreCase(key)||"User-Agent".equalsIgnoreCase(key)||
                            "Origin".equalsIgnoreCase(key))&&value.length()<1024&&!value.contains("\r")&&!value.contains("\n"))
                            h.put(key,value);
                    }
                    r.reason="video";r.tried++;
                    boolean played=false;
                    try{played=render(u,h);}
                    catch(InterruptedException stop){throw stop;}
                    catch(Exception ignored){}
                    if(played)r.player="android";
                    if(!played&&!live&&!Thread.currentThread().isInterrupted()){
                        played=renderMedia3(u,h,"M3U8".equals(format));
                        if(played)r.player="media3";
                    }
                    if(played){if(review(api,r))return; r.video=OK;r.reason="frame";return;}
                }
            }catch(Exception ignored){}
            if(r.tried>=2)break;
        }
        if(noDetails&&!OK.equals(r.detail))r.detail=FAIL;
        if(r.tried>0||noLinks||FAIL.equals(r.detail)){
            r.video=FAIL;r.reason=r.tried>0?"video":noLinks?"links":"detail";
        }
    }

    static void execute()throws Exception{
        String plan;
        try(BufferedReader b=new BufferedReader(new FileReader(new File(DIR,"plan.json")))){plan=b.readLine();}
        JSONObject jobs=new JSONObject(plan);
        for(int i=0;i<120&&!Boolean.TRUE.equals(prop(singleton("plugins.PluginManager"),"LoadedLocalPlugins"));i++)
            Thread.sleep(500);
        List<?> all=new ArrayList<>(list(prop(singleton("APIHolder"),"AllProviders")));
        Map<String,List<Object>> providers=new HashMap<>();
        for(Object a:all){
            String name=new File(str(apiProp(a,"SourcePlugin"))).getName();
            providers.computeIfAbsent(name,k->new ArrayList<>()).add(a);
        }
        ExecutorService pool=Executors.newFixedThreadPool(4);
        Iterator<String> keys=jobs.keys();
        while(keys.hasNext()){
            String id=keys.next();
            JSONObject spec=jobs.getJSONObject(id);
            Result out=new Result(id,spec);
            pool.submit(()->{
                Thread t=new Thread(()->{
                    try{
                        for(Object api:providers.getOrDefault(id+".cs3",Collections.emptyList())){
                            runProvider(api,out,spec.optBoolean("live",false));
                            if(OK.equals(out.video)||HOLD.equals(out.video))break;
                        }
                    }catch(Throwable ex){if(!HOLD.equals(out.video))out.reason="api";}
                });
                t.setDaemon(true);
                try{
                    t.start();t.join(72000);
                    if(t.isAlive()){t.interrupt();if(!HOLD.equals(out.video)){out.reason="timeout";out.video=NA;}}
                    out.emit();
                }catch(Exception ignored){}
            });
        }
        pool.shutdown();
        if(pool.awaitTermination(27,TimeUnit.MINUTES))
            write(new File(DIR,"complete"),Integer.toString(jobs.length()),false);
    }
    @Override public void load(Context context){
        if(!STARTED.compareAndSet(false,true))return;
        app=context.getApplicationContext();
        new Thread(()->{
            try{execute();}
            catch(Throwable e){
                try{write(new File(DIR,"failure"),e.getClass().getSimpleName(),false);}catch(Exception ignored){}
            }
        },"SeyirTest").start();
    }
}
