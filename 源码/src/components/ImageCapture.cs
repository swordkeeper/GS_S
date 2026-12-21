using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Drawing;
using System.Drawing.Imaging;
using System.Windows.Automation;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using A = System.Windows.Automation.AutomationElement;

partial class WeChatReader {
    class Target {
        public A node;
        public string area,token,url,anchor;
        public int index;
        public bool card;
    }
    static List<Target> targets=new List<Target>();
    [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h,IntPtr dc,uint flags);
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(Point p);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h,uint flag);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h,uint msg,IntPtr w,IntPtr l);
    [StructLayout(LayoutKind.Sequential)] struct Bounds {public int left,top,right,bottom;}
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h,out Bounds b);
    static double Scale { get { return Math.Max(1.0,GetDpiForWindow(hwnd)/96.0); } }
    static string ImageLink(A e) {
        try {
            Uri url;
            if(Uri.TryCreate(Url(e),UriKind.Absolute,out url) && url.Scheme=="https" &&
               Regex.IsMatch(url.Host,@"^(mmbiz\.qpic\.cn|mmbiz\.qlogo\.cn|mmbiz\.qpic\.com|wx\.qlogo\.cn)$"))
                return url.AbsoluteUri;
        }catch(Exception){}
        return null;
    }
    static void AddImage(A e,string area,int index,bool card,string anchor) {
        int slot=targets.Count(t=>t.area==area&&t.index==index);
        string id=String.Join("|",mid,idx,area,index,slot,anchor,card);
        string token;
        using(var hash=SHA256.Create())
            token=BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(id))).Replace("-","");
        targets.Add(new Target{node=e,area=area,index=index,card=card,anchor=anchor,token=token,
            url=card?null:ImageLink(e)});
    }
    static void CommentImages(A e,int i,string label) {
        // Some Chromium builds flatten descendants into a single accessible button.
        // In that case save the bounded rendered card, including any inline chart.
        var r=e.Cached.BoundingRectangle;
        bool nonText=Regex.IsMatch(label,@"，(?:\d+年)?\d+月\d+日$|，(?:刚刚|昨天|今天|前天|\d+(?:小时|分钟|天|秒)前)$|，(?:\[图片\]|【图片】)$");
        bool found=false;
        foreach(A image in e.FindAll(TreeScope.Descendants,new PropertyCondition(A.ControlTypeProperty,ControlType.Image))){
            var rect=image.Current.BoundingRectangle;
            if(rect.IsEmpty || Math.Min(rect.Width,rect.Height)<36*Scale)continue;
            AddImage(image,"comment",i,false,label);found=true;
        }
        if(!found && (nonText || (!r.IsEmpty && r.Height>=84*Scale)))
            AddImage(e,"comment",i,true,label);
    }
    static Rectangle Box(A e){
        var r=e.Current.BoundingRectangle;
        if(r.IsEmpty||r.Width<2||r.Height<2)return Rectangle.Empty;
        return Rectangle.FromLTRB((int)Math.Floor(r.Left),(int)Math.Floor(r.Top),
            (int)Math.Ceiling(r.Right),(int)Math.Ceiling(r.Bottom));
    }
    static void Confirm(Target t,string key) {
        Guard();
        if(!Inspect(hwnd)||mode!="article"||mid+"-"+idx!=key)throw new Exception("采集图片时文章发生变化");
        if(t.card && t.node.Current.Name.Trim()!=t.anchor)throw new Exception("留言已移动");
    }
    static bool Inside(int x,int y) {
        return GetAncestor(WindowFromPoint(new Point(x,y)),2)==hwnd;
    }
    static bool Wheel(Rectangle page,int direction){
        int x=page.Left+page.Width/2,y=page.Top+page.Height/2;
        Guard();
        if(!Inside(x,y))return false;
        IntPtr child=WindowFromPoint(new Point(x,y));
        int coord=unchecked((x&65535)|(y<<16));
        return PostMessage(child,0x20a,new IntPtr((direction*120)<<16),new IntPtr(coord));
    }
    static bool HasDetail(Bitmap b,Rectangle r){
        int low=765,high=0;
        for(int y=r.Top;y<r.Bottom;y+=Math.Max(1,r.Height/64))
            for(int x=r.Left;x<r.Right;x+=Math.Max(1,r.Width/100)){
                Color p=b.GetPixel(x,y);
                int sum=p.R+p.G+p.B;
                low=Math.Min(low,sum);high=Math.Max(high,sum);
            }
        return high-low>28;
    }
    static bool CopyRegion(Bitmap dst,Rectangle area,int offset){
        Bounds w;
        if(!GetWindowRect(hwnd,out w))return false;
        Rectangle part=new Rectangle(area.Left-w.left,area.Top-w.top,area.Width,area.Height);
        if(part.Left<0||part.Top<0||part.Right>w.right-w.left||part.Bottom>w.bottom-w.top)return false;
        Guard();
        using(var bmp=new Bitmap(w.right-w.left,w.bottom-w.top,PixelFormat.Format24bppRgb)){
            bool printed=false;
            using(var g=Graphics.FromImage(bmp)){
                var dc=g.GetHdc();
                try{printed=PrintWindow(hwnd,dc,2);}finally{g.ReleaseHdc(dc);}
            }
            Guard();
            using(var g=Graphics.FromImage(dst)){
                if(printed && HasDetail(bmp,part)){
                    g.DrawImage(bmp,new Rectangle(0,offset,part.Width,part.Height),part,GraphicsUnit.Pixel);
                }else{
                    // A GPU surface may print black. Only read a fully visible article region.
                    if(!SystemInformationBounds().Contains(area))return false;
                    for(int y=area.Top;y<area.Bottom;y+=12)
                        for(int x=area.Left;x<area.Right;x+=12)if(!Inside(x,y))return false;
                    Guard();g.CopyFromScreen(area.Left,area.Top,0,offset,area.Size,CopyPixelOperation.SourceCopy);
                    Guard();
                }
            }
        }
        return true;
    }
    static Rectangle SystemInformationBounds(){return System.Windows.Forms.SystemInformation.VirtualScreen;}
    static object Capture(string arg){
        string[] parts=arg.Split('|');
        string key=mid+"-"+idx;
        if(parts.Length!=2||parts[0]!=key)throw new Exception("图片与文章不匹配");
        Target t=targets.SingleOrDefault(x=>x.token==parts[1]);
        var miss=new{mode="missing"};
        if(t==null)return miss;
        Confirm(t,key);
        var viewport=Box(doc);
        // Exclude the fixed bottom toolbar and edge shadows.
        viewport.Height-=(int)Math.Ceiling(68*Scale);
        if(viewport.Height<140||viewport.Width<80)return miss;
        var start=Box(t.node);
        if(start.IsEmpty||start.Width>viewport.Width+3||start.Height>24000||(long)start.Width*start.Height>24000000)return miss;
        if(!viewport.Contains(start)){
            object pattern;
            if(t.node.TryGetCurrentPattern(ScrollItemPattern.Pattern,out pattern)){
                try{((ScrollItemPattern)pattern).ScrollIntoView();}catch(InvalidOperationException){}
                Thread.Sleep(420);
            }
        }
        start=Box(t.node);
        if(start.IsEmpty||start.Width>viewport.Width+3||start.Height>24000||(long)start.Width*start.Height>24000000)return miss;
        int copied=0,prev=int.MinValue,stuck=0;
        using(var dst=new Bitmap(start.Width,start.Height,PixelFormat.Format24bppRgb)){
            for(int k=0;k<50&&copied<start.Height;k++){
                Confirm(t,key);
                Rectangle r=Box(t.node);
                if(r.Size!=start.Size||r.Left<viewport.Left-2||r.Right>viewport.Right+2)return miss;
                if(prev==r.Top && ++stuck>=3)return miss;
                if(prev!=r.Top)stuck=0;
                prev=r.Top;
                int y=r.Top+copied;
                if(y>=viewport.Top&&y<viewport.Bottom){
                    int n=Math.Min(start.Height-copied,viewport.Bottom-y);
                    if(!CopyRegion(dst,new Rectangle(r.Left,y,r.Width,n),copied))return miss;
                    Confirm(t,key);
                    if(Box(t.node)!=r)return miss;
                    copied+=n;
                    if(copied>=start.Height)break;
                }
                int delta=r.Top+copied-viewport.Top;
                int steps=Math.Max(1,Math.Min(4,(int)(Math.Abs(delta)/(150*Scale))));
                if(!Wheel(viewport,delta<0?steps:-steps))return miss;
                Thread.Sleep(320);
            }
            if(copied!=start.Height||!HasDetail(dst,new Rectangle(0,0,dst.Width,dst.Height)))return miss;
            using(var ms=new MemoryStream()){
                dst.Save(ms,ImageFormat.Png);
                if(ms.Length>24000000)return miss;
                return new{mode="pixels",aid=key,token=t.token,png=Convert.ToBase64String(ms.ToArray())};
            }
        }
    }
}
