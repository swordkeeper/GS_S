/* Adapter for the Windows WeChat reading window. Only public profile and
 * article accessibility controls are used. No process memory or login data.
 * Build with the .NET Framework 4 compiler. */
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using System.Windows.Forms;
using A = System.Windows.Automation.AutomationElement;
using Cond = System.Windows.Automation.Condition;

partial class WeChatReader {
    static readonly string Biz=Environment.GetEnvironmentVariable("GS_PROFILE_BIZ"), Name=Environment.GetEnvironmentVariable("GS_PROFILE_NAME"), Profile=Environment.GetEnvironmentVariable("GS_PROFILE_KEY");
    static readonly Regex More = new Regex(@"^(?:展开|查看|还有|共)?\s*\d+\s*条回复$|^(?:展开|查看)(?:更多|全部)回复$");
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength=36000000 };
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
    static IntPtr hwnd;
    static A doc;
    static string mode,mid,idx,sn,title;
    static List<A> nodes;
    static List<A> cards;
    static List<A> folds;
    static bool stop { get { return GetAsyncKeyState(27)<0; } }
    static string Text(A e) {return (e.Cached.Name??"").Trim();}
    static string ID(A e) {return e.Cached.AutomationId??"";}
    static ControlType Role(A e) {return e.Cached.ControlType;}
    static string Url(A e) {
        object pat;
        if(!e.TryGetCurrentPattern(ValuePattern.Pattern,out pat)) return "";
        return ((ValuePattern)pat).Current.Value;
    }
    static string Field(Uri u,string name) {
        var m=Regex.Match(u.Query,@"[?&]"+name+@"=([^&]*)");
        return Uri.UnescapeDataString(m.Groups[1].Value);
    }
    // Only inspect public subscription documents. Never activate a window in this pass.
    static string ProfileKey(string raw) {
        const string prefix="weixin://resourceid/SubscriptionProfile/";
        if(!raw.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))return "";
        string value=Uri.UnescapeDataString(raw.Substring(prefix.Length));
        var id=Regex.Match(value,@"(?<![\w])gh_[a-zA-Z0-9_]+");
        return id.Success?id.Value:value;
    }
    static object Discover() {
        var found=new List<object>();
        var documents=new PropertyCondition(A.ControlTypeProperty,ControlType.Document);
        foreach(A w in A.RootElement.FindAll(TreeScope.Children,Cond.TrueCondition)){
            try {
                var handle=new IntPtr(w.Current.NativeWindowHandle);
                if(!IsReader(handle))continue;
                foreach(A e in w.FindAll(TreeScope.Descendants,documents)){
                    if(stop)throw new OperationCanceledException();
                    string key=ProfileKey(Url(e)??"");
                    if(String.IsNullOrEmpty(key)||e.Current.IsOffscreen)continue;
                    string account=(e.Current.Name??"").Trim();
                    if(String.IsNullOrEmpty(account))continue;
                    doc=e;mode="profile";Collect();
                    var ids=new HashSet<string>();
                    foreach(A card in cards) {
                        Uri link;
                        if(!Uri.TryCreate(card.Cached.HelpText,UriKind.Absolute,out link)
                            ||link.Host!="mp.weixin.qq.com"||link.AbsolutePath!="/s")continue;
                        var biz=Field(link,"__biz");
                        if(!String.IsNullOrEmpty(biz))ids.Add(biz);
                    }
                    found.Add(new {hwnd=handle.ToInt64(),name=account,profile=key,
                        match=ids.Contains(Biz),other=ids.Any(x=>x!=Biz),cards=cards.Select(Text).ToArray()});
                }
            }catch(OperationCanceledException){throw new Exception("用户停止");}
             catch(ElementNotAvailableException){}
             catch(InvalidOperationException){}
             catch(COMException){}
        }
        return new {mode="discovery",profiles=found};
    }
    static bool Identify(A e) {
        string raw=Url(e)??"", t=(e.Current.Name??"").Trim();
        if(t==Name && ProfileKey(raw)==Profile){
            mode="profile"; title=t; doc=e; mid=""; return true;
        }
        Uri u;
        if(!Uri.TryCreate(raw,UriKind.Absolute,out u)||u.Host!="mp.weixin.qq.com"||u.AbsolutePath!="/s"||Field(u,"__biz")!=Biz) return false;
        string m=Field(u,"mid"),i=Field(u,"idx"),sig=Field(u,"sn");
        if(!Regex.IsMatch(m,@"^[0-9]+$") || !Regex.IsMatch(i,@"^[0-9]+$") || !Regex.IsMatch(sig,@"^[a-fA-F0-9]{32}$"))return false;
        mode="article";mid=m;idx=i;sn=sig;title=t;doc=e;return true;
    }
    static bool Inspect(IntPtr h) {
        var w=A.FromHandle(h);
        var condition=new PropertyCondition(A.ControlTypeProperty,ControlType.Document);
        var first=w.FindFirst(TreeScope.Descendants,condition);
        if(first!=null && Identify(first)){hwnd=h;return true;}
        // During tab transitions the first exposed document may be an empty frame.
        foreach(A candidate in w.FindAll(TreeScope.Descendants,condition)){
            if(Identify(candidate)){hwnd=h;return true;}
        }
        return false;
    }
    static bool IsReader(IntPtr h){
        if(h==IntPtr.Zero)return false;
        try{return Process.GetProcessById(A.FromHandle(h).Current.ProcessId).ProcessName=="WeChatAppEx";}
        catch(Exception){return false;}
    }
    static bool Locate(long target) {
        if(target!=0){
            IntPtr current=GetForegroundWindow();
            if(current!=new IntPtr(target)) {
                // A closed tab can reveal a different top-level reader. Only allow
                // rebinding to a confirmed GS_S document, not a chat or another app.
                if(!IsReader(current)||!Inspect(current))throw new Background();
                return true;
            }
            return IsReader(current)&&Inspect(current);
        }
        var matches=new List<IntPtr>();
        foreach(A w in A.RootElement.FindAll(TreeScope.Children,Cond.TrueCondition)){
            try {
                if(Process.GetProcessById(w.Current.ProcessId).ProcessName!="WeChatAppEx")continue;
                IntPtr h=new IntPtr(w.Current.NativeWindowHandle);
                if(Inspect(h))matches.Add(h);
            }catch(Exception){}
        }
        if(matches.Count>1){
            var profiles=matches.Where(h=>Inspect(h)&&mode=="profile").ToList();
            if(profiles.Count==1)return Inspect(profiles[0]);
            throw new Exception("检测到多个 GS_S 阅读窗口，请只保留一个目标窗口。");
        }
        return matches.Count==1;
    }
    static void Collect() {
        var c=new CacheRequest();
        c.Add(A.NameProperty);c.Add(A.AutomationIdProperty);c.Add(A.ControlTypeProperty);
        c.Add(A.BoundingRectangleProperty);c.Add(A.HelpTextProperty);
        Cond filter=Cond.TrueCondition;
        if(mode=="profile")filter=new PropertyCondition(A.ControlTypeProperty,ControlType.Button);
        using(c.Activate()) nodes=doc.FindAll(TreeScope.Descendants,filter).Cast<A>().ToList();
        if(mode=="profile"){
            cards=nodes.Where(e=>Role(e)==ControlType.Button && Regex.IsMatch(Text(e),@"\s阅读\s*[\d万+]+")).ToList();
            return;
        }
        if(!nodes.Any(e=>ID(e)=="js_name" && Text(e)==Name))throw new Exception("等待作者标识");
        var heading=nodes.FirstOrDefault(e=>ID(e)=="activity-name");
        if(heading!=null&&Text(heading)!="")title=Text(heading);
        folds=new List<A>();
    }
    static object Snapshot(){
        if(mode=="profile"){
            var links=new Dictionary<string,string>();
            foreach(var entry in cards){
                Uri link;
                if(!Uri.TryCreate(entry.Cached.HelpText,UriKind.Absolute,out link)||
                   link.Host!="mp.weixin.qq.com"||Field(link,"__biz")!=Biz)continue;
                var key=Field(link,"mid")+"-"+Field(link,"idx");
                if(Regex.IsMatch(key,@"^\d+-\d+$"))links[Text(entry)]=key;
            }
            int visible=0;
            var box=doc.Current.BoundingRectangle;
            foreach(var card in cards){
                var rect=card.Cached.BoundingRectangle;
                if(!rect.IsEmpty&&rect.IntersectsWith(box))visible++;
            }
            return new {mode,hwnd=hwnd.ToInt64(),cards=cards.Select(Text).ToArray(),links,visible};
        }
        targets.Clear();
        var labels=new List<string>();var left=new List<int>();var body=new List<string>();
        var body_left=new List<int>();var body_top=new List<int>();
        string date="";bool inside=false;
        foreach(A e in nodes){
            var n=Text(e);var role=Role(e);
            if(date==""&&Regex.IsMatch(n,@"^\d{4}年\d+月\d+日\s+\d+:\d+"))date=n;
            if(ID(e)=="js_content"){
                var c=new CacheRequest();c.Add(A.NameProperty);c.Add(A.ControlTypeProperty);
                c.Add(A.BoundingRectangleProperty);
                using(c.Activate())foreach(A child in e.FindAll(TreeScope.Descendants,Cond.TrueCondition)){
                    if(Role(child)==ControlType.Text||Role(child)==ControlType.Hyperlink){
                        body.Add(child.Cached.Name??"");
                    }else if(Role(child)==ControlType.Image){
                        AddImage(child,"body",body.Count,false,Text(child));
                        body.Add("〔原文图片〕");
                    }else continue;
                    var position=child.Cached.BoundingRectangle;
                    body_left.Add(position.IsEmpty?-1:(int)position.Left);
                    body_top.Add(position.IsEmpty?-1:(int)position.Top);
                }
            }
            if(Regex.IsMatch(n,@"^留言\s*\d+$")){
                if(inside && labels.Count>1)break;
                if(inside)continue;
                inside=true;
            }
            if(!inside)continue;
            if(n=="已无更多数据"){labels.Add(n);left.Add(-1);break;}
            if(n.Contains("，")&&role==ControlType.Button || More.IsMatch(n) || Regex.IsMatch(n,@"^留言\s*\d+$") || n=="赞" || Regex.IsMatch(n,@"^\d+$")){
                if(More.IsMatch(n)&&role==ControlType.Button)folds.Add(e);
                if(role==ControlType.Button && n.Contains("，"))CommentImages(e,labels.Count,n);
                labels.Add(n);
                var rect=e.Cached.BoundingRectangle;
                left.Add(rect.IsEmpty?-1:(int)rect.Left);
            }
        }
        // Recheck the URL after accessibility traversal in case the user switched tabs.
        Uri verified;
        if(!Uri.TryCreate(Url(doc),UriKind.Absolute,out verified)||verified.Host!="mp.weixin.qq.com"
           ||verified.AbsolutePath!="/s"||Field(verified,"__biz")!=Biz||Field(verified,"mid")!=mid
           ||Field(verified,"idx")!=idx||Field(verified,"sn")!=sn)throw new Exception("页面正在切换");
        return new {mode,hwnd=hwnd.ToInt64(),biz=Field(verified,"__biz"),mid,idx,sn,title,body,body_left,body_top,date,labels,left,
            folds=folds.Count, captured=DateTime.UtcNow.ToString("o"),media_scan=true,
            targets=targets.Select(t=>new {t.area,t.index,t.token,t.url,t.card}).ToArray()};
    }
    static void Focus(){
        if(stop)throw new Exception("用户停止");
        if(IsIconic(hwnd))ShowWindow(hwnd,9);
        if(GetForegroundWindow()!=hwnd)SetForegroundWindow(hwnd);
        for(int n=0;n<45 && GetForegroundWindow()!=hwnd && !stop;n++)Thread.Sleep(200);
        Thread.Sleep(220);
        Guard();
    }
    class Background: Exception {}
    static void Guard(){
        if(stop)throw new Exception("用户停止");
        if(GetForegroundWindow()!=hwnd)throw new Background();
        if(Process.GetProcessById(A.FromHandle(hwnd).Current.ProcessId).ProcessName!="WeChatAppEx")
            throw new Exception("微信窗口已变化");
    }
    static string CardKey(string s){
        return Regex.Replace(Regex.Split(s,@"\s阅读\s*[\d万+]+")[0],@"\s+","");
    }
    static bool BringIntoView(A entry){
        Guard();
        object p;
        try {
            if(entry.TryGetCurrentPattern(ScrollItemPattern.Pattern,out p)){
                ((ScrollItemPattern)p).ScrollIntoView();
                return true;
            }
        }catch(InvalidOperationException){}
        catch(NotSupportedException){}
        return false;
    }
    static bool ScrollList(A last){
        // WeChat can put the feed inside its own scrollable pane.
        A parent=last;
        for(int depth=0;depth<16;depth++){
            parent=TreeWalker.ControlViewWalker.GetParent(parent);
            if(parent==null)break;
            var type=parent.Current.ControlType;
            if(type==ControlType.Window)break;
            object pattern;
            if(parent.TryGetCurrentPattern(ScrollPattern.Pattern,out pattern)){
                var list=(ScrollPattern)pattern;
                try{
                    if(list.Current.VerticallyScrollable){
                        Guard();
                        list.Scroll(ScrollAmount.NoAmount,ScrollAmount.LargeIncrement);
                        return true;
                    }
                }catch(InvalidOperationException){}
                catch(NotSupportedException){}
            }
            if(type==ControlType.Document)break;
        }
        return false;
    }
    static void ProfileScroll(string cmd){
        if(cards.Count==0)throw new Exception("等待目录加载");
        Guard();
        if(cmd=="next"){
            // Jump to the last *loaded* card. This is not necessarily the last post.
            if(!BringIntoView(cards.Last())&&!ScrollList(cards.Last())){
                Guard();SendKeys.SendWait("{PGDN}");
            }
            return;
        }
        if(cmd=="pane"&&ScrollList(cards.Last()))return;
        if(cmd=="wheel"){
            // Chromium may expose a nested scroll area. Wheel its center even
            // when the last accessible card reports that it is already visible.
            var box=Box(doc);
            if(box.IsEmpty||!Wheel(box,-4)){Guard();SendKeys.SendWait("{PGDN}");}
            return;
        }
        if(cmd=="pagedown"||cmd=="pane"){
            Guard();SendKeys.SendWait("{PGDN}");return;
        }
        Guard();SendKeys.SendWait("^{END}");
    }
    static void Invoke(A e) {
        Guard();
        object pat;
        if(!e.TryGetCurrentPattern(InvokePattern.Pattern,out pat))throw new Exception("控件不支持打开");
        if(e.Current.Name.Trim()!=Text(e))throw new Exception("列表已改变");
        ((InvokePattern)pat).Invoke();
    }
    static object Run(string[] args) {
        string cmd=args[0];long h=long.Parse(args[1]);
        if(stop)throw new Exception("用户停止");
        if(cmd=="home"){
            // Recovery after a confirmed close only. Never send a key to a new handle.
            hwnd=new IntPtr(h);
            if(h==0||GetForegroundWindow()!=hwnd||!IsReader(hwnd))return new {mode="wait"};
            Guard();
            if(Inspect(hwnd)&&mode=="profile")return new {mode="ok"};
            Guard();SendKeys.SendWait("^1");return new {mode="ok"};
        }
        if(cmd=="start" && h!=0) {
            var selected=new IntPtr(h);
            if(!IsReader(selected)||!Inspect(selected)||mode!="profile")return new {mode="changed"};
        } else if(!Locate(h))return new {mode="wait"};
        if(h!=0 && h!=hwnd.ToInt64() && cmd!="read")return new{mode="changed"};
        if(cmd=="read"&&h!=0)Guard();
        if(cmd=="start"){
            Focus();
            if(!Inspect(hwnd)||mode!="profile")return new {mode="changed"};
        }
        if(cmd=="return"){
            if(mode=="profile")return new {mode="ok"};
            if(mode!="article"||args[2]!=mid+"-"+idx)throw new Exception("标签已切换，未关闭");
            Guard();SendKeys.SendWait("^w");
            return new {mode="ok"};
        }
        if(cmd=="profile" && mode!="profile")return new {mode="wait"};
        Collect();
        if(cmd=="read"||cmd=="start"||cmd=="profile")return Snapshot();
        Guard();
        if(mode=="profile"){
            if(cmd=="open"){
                string card=Encoding.UTF8.GetString(Convert.FromBase64String(args[2]));
                var items=cards.Where(e=>Text(e)==card).ToList();
                if(items.Count==0)items=cards.Where(e=>CardKey(Text(e))==CardKey(card)).ToList();
                if(items.Count!=1)return new{mode="changed"};
                if(!items[0].Cached.BoundingRectangle.IntersectsWith(doc.Current.BoundingRectangle)){
                    BringIntoView(items[0]);Thread.Sleep(380);
                }
                Guard();
                Invoke(items[0]);
            }else if(cmd=="next"||cmd=="wheel"||cmd=="pane"||cmd=="pagedown"||cmd=="end"){
                ProfileScroll(cmd);
            }else throw new Exception("不适用的目录操作");
        }else{
            Snapshot();
            if(cmd=="capture" && args.Length==3)return Capture(args[2]);
            if(args.Length<3||args[2]!=mid+"-"+idx)throw new Exception("文章已变化，已停止操作");
            if(cmd=="expand"&&folds.Count>0)Invoke(folds[0]);
            else if(cmd=="more"){
                var content=nodes.FirstOrDefault(e=>ID(e)=="js_content");
                if(content==null)throw new Exception("找不到正文");
                Guard();SendKeys.SendWait("^{END}");
            }else throw new Exception("不适用的文章操作");
        }
        return new{mode="ok"};
    }
    [STAThread]
    static void Main(string[] args){
        Console.OutputEncoding=new UTF8Encoding(false);
        SetProcessDPIAware();
        try{
            if(String.IsNullOrWhiteSpace(Biz))throw new Exception("文章库缺少来源标识");
            if(args[0]=="discover"){Console.WriteLine(Json.Serialize(Discover()));return;}
            if(String.IsNullOrWhiteSpace(Name)||String.IsNullOrWhiteSpace(Profile))throw new Exception("未识别公众号列表");
            Console.WriteLine(Json.Serialize(Run(args)));
        }
        catch(Background){Console.WriteLine(Json.Serialize(new{mode="background"}));}
        catch(Exception e){Console.WriteLine(Json.Serialize(new{mode="error",error=e is ElementNotAvailableException?"页面正在切换":e.Message.Substring(0,Math.Min(90,e.Message.Length))}));}
    }
}
