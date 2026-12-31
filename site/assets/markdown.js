(function(root){
  "use strict";

  /* Markdown 块结构与 scripts/lib/markdown.py 对齐。 */
  var RE_IMG = /^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$/;
  var RE_CALLOUT = /^:::\s*([A-Za-z]*)\s*$/;
  var RE_FENCE = /^```\s*([\p{L}\p{N}_+#.-]*)(.*)$/u;
  var RE_OL = /^\p{Nd}+\.\s+/u;
  var RE_UL = /^[-*+]\s+/;
  var RE_HR = /^(?:-{3,}|\*{3,}|_{3,})\s*$/;
  var RE_INLINE = /(!\[[^\]]*\]\([^)]*\))|(`[^`]+`)|(\*\*[^*]+\*\*)|(==[^=]+==)|(\+\+[^+]+\+\+)|(\*[^*]+\*)|\[([^\]]+)\]\(([^)]+)\)/g;
  var RE_INLINE_IMG = /^!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)$/;
  var RE_H2_MANUAL_NUM = /^\s*(\d{1,2}|[一二三四五六七八九十]+)\s*[｜|]\s*(.+)$/u;

  function parseInline(text){
    var runs = [], pos = 0, m;
    RE_INLINE.lastIndex = 0;
    while((m = RE_INLINE.exec(text))){
      if(m.index > pos) runs.push({text: text.slice(pos, m.index)});
      var tok = m[0];
      if(m[1]){
        var im = RE_INLINE_IMG.exec(m[1]);
        if(im) runs.push({text: im[1] || "", image: im[2], caption: im[3] || ""});
        else runs.push({text: m[1]});
      }
      else if(m[2]) runs.push({text: tok.slice(1, -1), code: true});
      else if(m[3]) runs.push({text: tok.slice(2, -2), bold: true});
      else if(m[4]) runs.push({text: tok.slice(2, -2), highlight: true});
      else if(m[5]) runs.push({text: tok.slice(2, -2), underline: true});
      else if(m[6]) runs.push({text: tok.slice(1, -1), italic: true});
      else runs.push({text: m[7], link: m[8]});
      pos = m.index + tok.length;
    }
    if(pos < text.length) runs.push({text: text.slice(pos)});
    if(!runs.length) runs.push({text: ""});
    return runs;
  }

  function isCalloutBoundary(line){
    var s = line.trim();
    if(!s) return false;
    return s.startsWith("# ") || s.startsWith("## ") || s.startsWith("### ") ||
      s.startsWith("```") || RE_HR.test(s) || RE_IMG.test(s);
  }

  function parse(md){
    var lines = md.replace(/\r\n?/g, "\n").split("\n");
    var blocks = [], para = [], i = 0, n = lines.length;

    function flush(){
      if(para.length){
        var text = para.join("");
        if(text) blocks.push({type: "p", runs: parseInline(text)});
      }
      para = [];
    }

    while(i < n){
      var line = lines[i].trim(), m;

      if(!line){ flush(); i++; continue; }

      if((m = RE_CALLOUT.exec(line))){
        flush();
        var variant = (m[1] || "tip").toLowerCase();
        i++;
        var body = [];
        while(i < n){
          var cur = lines[i], cs = cur.trim();
          if(cs === ":::"){ i++; break; }
          // 未闭合：遇到下一个 callout / 块级结构就地收束，不吞掉后面的正文
          if(RE_CALLOUT.test(cs) || isCalloutBoundary(cur)) break;
          body.push(cur);
          i++;
        }
        blocks.push({type: "callout", variant: variant, blocks: parse(body.join("\n"))});
        continue;
      }

      if((m = RE_FENCE.exec(line))){
        flush();
        var lang = m[1] || "";
        i++;
        var buf = [];
        while(i < n && !lines[i].trim().startsWith("```")){ buf.push(lines[i]); i++; }
        if(i < n) i++;
        blocks.push({type: "code", lang: lang, text: buf.join("\n").replace(/\n+$/, "")});
        continue;
      }

      if(line.startsWith("### ")){ flush(); blocks.push({type: "h3", text: line.slice(4).trim()}); i++; continue; }
      if(line.startsWith("## ")){ flush(); blocks.push({type: "h2", text: line.slice(3).trim()}); i++; continue; }
      if(line.startsWith("# ")){ flush(); blocks.push({type: "title", text: line.slice(2).trim()}); i++; continue; }
      if(RE_HR.test(line)){ flush(); blocks.push({type: "hr"}); i++; continue; }

      if((m = RE_IMG.exec(line))){
        flush();
        blocks.push({type: "img", src: m[2], alt: m[1] || "", caption: m[3] || ""});
        i++;
        continue;
      }

      if(line.startsWith(">")){
        flush();
        var quote = [];
        while(i < n && lines[i].trim().startsWith(">")){
          quote.push(lines[i].trim().replace(/^>+/, "").trim());
          i++;
        }
        var first = quote[0] || "";
        var mq = /^\[!(QUOTE|TIP|NOTE|WARN|TLDR|SUCCESS)\]\s*(.*)$/i.exec(first);
        if(mq){
          var tag = mq[1].toUpperCase();
          var rest = [mq[2].trim()].filter(Boolean).concat(quote.slice(1)).join(" ").trim();
          if(tag === "QUOTE") blocks.push({type: "golden", runs: parseInline(rest)});
          else blocks.push({type: "callout", variant: tag.toLowerCase(),
                            blocks: [{type: "p", runs: parseInline(rest)}]});
        }else{
          blocks.push({type: "quote", runs: parseInline(quote.join(" "))});
        }
        continue;
      }

      var ordered = RE_OL.test(line);
      var reList = ordered ? RE_OL : RE_UL;
      if(reList.test(line)){
        flush();
        var items = [];
        while(i < n && reList.test(lines[i].trim())){
          items.push(parseInline(lines[i].trim().replace(reList, "")));
          i++;
        }
        blocks.push({type: ordered ? "ol" : "ul", items: items});
        continue;
      }

      para.push(line);
      i++;
    }

    flush();
    return blocks;
  }

  function esc(s){
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function escAttr(s){
    return esc(s).replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function safeImageSrc(src){
    if(typeof src !== "string" || /[\x00-\x1f\x7f\\]/.test(src)) return "";
    src = src.trim();
    if(!src) return "";
    // 离线构建会把本地图转为 Base64 JPEG；其他 data 类型不进入图片属性。
    if(/^data:image\/(?:jpeg|png|gif|webp);base64,[A-Za-z0-9+/]+={0,2}$/i.test(src)) return src;
    try{
      // 用固定基准检查协议，但保留相对路径，让页面按实际位置加载。
      var protocol = new URL(src, "https://example.invalid/").protocol;
      return protocol === "http:" || protocol === "https:" ? src : "";
    }catch(e){
      return "";
    }
  }

  /* 全内联样式，便于复制到公众号编辑器。 */
  function S(th, key){ return escAttr(th[key] || ""); }

  function renderRuns(runs, th){
    var out = "";
    (runs || []).forEach(function(r){
      if(r.image){
        out += '<img src="' + escAttr(safeImageSrc(r.image)) + '" alt="' + escAttr(r.text || "") +
          '" style="' + S(th, "img") + '" />';
        return;
      }
      var t = esc(r.text || "");
      if(!t) return;
      if(r.code) out += '<code style="' + S(th, "code") + '">' + t + '</code>';
      else if(r.bold) out += '<strong style="' + S(th, "strong") + '">' + t + '</strong>';
      else if(r.highlight) out += '<span style="' + S(th, "highlight") + '">' + t + '</span>';
      else if(r.underline) out += '<span style="' + S(th, "underline") + '">' + t + '</span>';
      else if(r.italic) out += '<em style="' + S(th, "em") + '">' + t + '</em>';
      else if(r.link) out += '<span style="' + S(th, "a") + '">' + t + '</span>';
      else out += '<span style="' + S(th, "span") + '">' + t + '</span>';
    });
    return out;
  }

  function renderCalloutChildren(children, th, textStyle){
    return (children || []).map(function(child, idx){
      var extra = idx ? "margin-top:.6em;" : "";
      var t = child.type;
      if(t === "p") return '<div style="' + escAttr(textStyle + extra) + '">' + renderRuns(child.runs, th) + '</div>';
      if(t === "ul" || t === "ol"){
        var lis = (child.items || []).map(function(it){
          return '<li style="' + S(th, "li") + '">' + renderRuns(it, th) + '</li>';
        }).join("");
        return '<' + t + ' style="' + escAttr((th[t] || "") + extra) + '">' + lis + '</' + t + '>';
      }
      if(t === "quote") return '<blockquote style="' + escAttr((th.quote || "") + extra) + '">' + renderRuns(child.runs, th) + '</blockquote>';
      if(t === "code") return '<pre style="' + escAttr((th.codeblock || "") + extra) + '"><code style="' + S(th, "codetext") + '">' + esc(child.text || "") + '</code></pre>';
      if(t === "hr") return '<hr style="' + escAttr((th.hr || "") + extra) + '" />';
      var text = child.text || (child.runs || []).map(function(r){ return r.text || ""; }).join("");
      return text ? '<div style="' + escAttr(textStyle + extra) + '">' + esc(text) + '</div>' : "";
    }).join("");
  }

  function renderBlocks(blocks, th){
    var parts = [];
    var hasH2num = !!S(th, "h2num");
    var hasLead = !!S(th, "lead");
    var hrOrn = S(th, "hrOrn");
    var callouts = th.callouts || {};
    var h2Idx = 0, leadDone = false;

    blocks.forEach(function(b){
      var t = b.type;
      if(t === "title"){
        parts.push('<h1 style="' + S(th, "title") + '">' + esc(b.text) + '</h1>');
      }else if(t === "h2"){
        h2Idx++;
        if(hasH2num){
          var manual = RE_H2_MANUAL_NUM.exec(b.text);
          var num = manual ? manual[1] : String(h2Idx).padStart(2, "0");
          var heading = manual ? manual[2].trim() : b.text;
          parts.push('<h2 style="' + S(th, "h2") + '"><span style="' + S(th, "h2num") + '">' + esc(num) + '</span><span style="' + S(th, "h2text") + '">' + esc(heading) + '</span></h2>');
        }else{
          parts.push('<h2 style="' + S(th, "h2") + '">' + esc(b.text) + '</h2>');
        }
      }else if(t === "h3"){
        parts.push('<h3 style="' + S(th, "h3") + '">' + esc(b.text) + '</h3>');
      }else if(t === "p"){
        if(hasLead && !leadDone){
          parts.push('<p style="' + S(th, "lead") + '">' + renderRuns(b.runs, th) + '</p>');
          leadDone = true;
        }else{
          parts.push('<p style="' + S(th, "p") + '">' + renderRuns(b.runs, th) + '</p>');
        }
      }else if(t === "quote"){
        parts.push('<blockquote style="' + S(th, "quote") + '">' + renderRuns(b.runs, th) + '</blockquote>');
      }else if(t === "callout"){
        var cv = (Object.prototype.hasOwnProperty.call(callouts, b.variant) && callouts[b.variant]) || callouts.tip || {};
        parts.push('<div style="' + S(cv, "wrap") + '"><div style="' + S(cv, "label") + '">' + esc(cv.tag || "提示") +
          '</div>' + renderCalloutChildren(b.blocks, th, cv.text || "") + '</div>');
      }else if(t === "code"){
        var lang = (b.lang || "").trim();
        var txt = b.text || "";
        if(lang.toLowerCase() === "prompt" || lang === "提示词"){
          parts.push('<div class="xy-prompt-card" style="' + S(th, "promptcard") + '"><div style="' + S(th, "prompthead") + '"><div style="' + S(th, "promptlabel") + '">提示词</div><span class="xy-copy" style="' + S(th, "promptbtn") + '">复制提示词</span></div><pre class="xy-prompt-body" style="' + S(th, "promptbody") + '">' + esc(txt) + '</pre></div>');
        }else{
          parts.push('<pre style="' + S(th, "codeblock") + '"><code style="' + S(th, "codetext") + '">' + esc(txt) + '</code></pre>');
        }
      }else if(t === "golden"){
        parts.push('<div style="' + S(th, "golden") + '"><div style="' + S(th, "goldenText") + '">' + renderRuns(b.runs, th) + '</div></div>');
      }else if(t === "ul" || t === "ol"){
        var lis = (b.items || []).map(function(it){ return '<li style="' + S(th, "li") + '">' + renderRuns(it, th) + '</li>'; }).join("");
        parts.push('<' + t + ' style="' + S(th, t) + '">' + lis + '</' + t + '>');
      }else if(t === "hr"){
        if(hrOrn) parts.push('<div style="' + hrOrn + '">· · ·</div>');
        else parts.push('<hr style="' + S(th, "hr") + '" />');
      }else if(t === "img"){
        var src = safeImageSrc(b.src);
        var img = "";
        if(src) img = '<img src="' + escAttr(src) + '"' + (b.w && b.h ? ' width="' + parseInt(b.w, 10) + '" height="' + parseInt(b.h, 10) + '"' : '') + ' alt="' + escAttr(b.alt) + '" style="' + S(th, "img") + '" />';
        else if(b.alt) img = '<span style="' + S(th, "span") + '">' + esc(b.alt) + '</span>';
        if(b.caption) img += '<span style="' + S(th, "caption") + '">' + esc(b.caption) + '</span>';
        if(img) parts.push(img);
      }
    });

    return parts.join("\n");
  }

  function renderArticle(blocks, th){
    return '<section class="xy-article" style="' + S(th, "page") + '">\n' + renderBlocks(blocks, th) + '\n</section>';
  }

  root.XY_MARKDOWN = {parse: parse, renderArticle: renderArticle};
})(window);
