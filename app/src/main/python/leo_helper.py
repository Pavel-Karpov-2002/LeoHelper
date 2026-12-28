import asyncio
import base64
from collections import OrderedDict
import csv
import hashlib
import html
import io
import json
import re
import os
from pathlib import Path
import secrets
import sqlite3
import time
from threading import Thread
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from contextlib import contextmanager
from urllib.parse import parse_qs, urlsplit

from telethon import events, utils
from telethon.errors import FloodWaitError
from telethon.helpers import get_running_loop

from telethon.sync import TelegramClient
from telethon.tl.types import PhotoStrippedSize, ButtonTypeDefault, InlineButtonTypeCallback, MessageMediaWebPage, ReplyKeyboardHide

ROOT = Path.home() / ".leo-helper"

TOKEN = secrets.token_urlsafe(24)
BASE = "/" + TOKEN
BOT = "leomatchbot"
MESSAGE_COMMAND = "💌 📹 🎤"
SLEEP_COMMAND = "💤"
MAX_HISTORY_LIMIT = 1000
VIDEO_BLOCK = 256 * 1024
ESC = html.escape

APP_CSS = """
:root{color-scheme:light;--bg:#fbfaf9;--panel:#efeeef;--control:#e9e9eb;--ink:#201f25;--muted:#65616c;--line:#dedde1;--accent:#007d6c;--active:#fff;--heart:#007f66;--no:#c32b51;--gutter:clamp(8px,2.6vw,16px);--major:clamp(56px,17vw,74px)}
[data-theme=dark]{color-scheme:dark;--bg:#111216;--panel:#25262a;--control:#2b2c31;--ink:#fff;--muted:#b7b6c4;--line:#37383f;--accent:#8debd0;--active:#111216;--heart:#56efbd;--no:#ff7587}
*{box-sizing:border-box}
body{margin:0 auto;max-width:42rem;background:var(--bg);color:var(--ink);font:16px/1.4 Roboto,system-ui,sans-serif}
main{padding:var(--gutter) var(--gutter) var(--dock-height,70px);overflow:clip}
.journal{min-height:100dvh;touch-action:pan-y;padding:18px clamp(15px,4.6vw,26px) calc(var(--dock-height,70px) + 10px)}
header{display:flex;align-items:center;gap:4px;margin-bottom:12px}
header h1{margin-right:auto}
h1{font-size:30px;line-height:1.05;margin:0;letter-spacing:-.04em} h2{font-size:23px;line-height:1.18;margin:10px 0 4px}
button,a{-webkit-tap-highlight-color:transparent;touch-action:manipulation;transition:transform .16s ease,filter .16s ease,background-color .16s ease} button:active,a:active{transform:scale(.94);filter:brightness(.83);transition-duration:.075s}
button{font:inherit;color:inherit;background:var(--control);border:1px solid var(--line);border-radius:11px;cursor:pointer;min-height:44px}
a{color:var(--accent);text-decoration:none} :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
svg{display:inline-block;flex:none;width:20px;height:20px;vertical-align:middle}
.icon{display:inline-flex;align-items:center;justify-content:center;gap:5px;min-width:44px;min-height:44px;padding:0 7px;font-size:13px;font-weight:700}
#dock{position:fixed;z-index:3;bottom:0;left:50%;transform:translateX(-50%);width:min(100%,42rem);padding:0 var(--gutter) env(safe-area-inset-bottom);background:var(--bg)}
nav,.actions,.person{display:flex;align-items:center;gap:7px}
nav{display:grid;grid-template-columns:repeat(4,1fr);justify-items:center;min-height:clamp(58px,18vw,78px)}
nav .icon{min-width:clamp(54px,16vw,72px);height:clamp(44px,12vw,52px);position:relative;background:none;border:0;border-radius:32px;color:var(--muted)}
nav .icon svg,header .icon svg{width:26px;height:26px;stroke-width:1.75}
nav .icon[aria-current=page]{color:var(--accent);background:var(--panel)}
nav .auto[aria-checked=true]{color:var(--accent)}
nav .auto[aria-checked=true]:after{content:"";position:absolute;top:5px;right:9px;width:7px;height:7px;border-radius:50%;background:currentColor}
button:disabled{opacity:.5;cursor:default}
.notice{margin:6px;color:var(--muted);font-size:14px;overflow-wrap:anywhere}
#profile-form:has(.gallery) .notice{position:fixed;z-index:5;top:14%;left:50%;transform:translateX(-50%);width:max-content;max-width:88%;padding:9px 14px;border-radius:16px;background:#111216e8;color:white;pointer-events:none;text-align:center;margin:0}
.profile{position:relative}
.profile:not(:has(.gallery)){padding:8px}
.profile>p[role=status]{display:grid;place-items:center;min-height:60vh;text-align:center;color:var(--muted)}
.gallery{position:relative;overflow:hidden;border-radius:clamp(24px,8.7vw,40px);background:#15161a}
.gallery:before{content:"";position:absolute;inset:0;z-index:1;pointer-events:none;background:linear-gradient(#0e132133,transparent 17%,transparent 42%,#0a0a13c7 81%,#080912f5)}
.profile .slide{height:var(--photo-height,75vh);aspect-ratio:auto;max-height:none;background:#15161a}
button.slide:active{transform:none;filter:none}
.ratings{position:absolute;z-index:2;bottom:0;left:0;right:0;display:flex;justify-content:space-evenly;align-items:center;padding:0 2% clamp(13px,5vw,22px);gap:1%}
.ratings button{display:grid;place-items:center;color:#fff;border:1px solid #ffffff47;width:clamp(46px,13vw,56px);aspect-ratio:1;border-radius:50%;background:#ffffff0e;backdrop-filter:blur(16px);padding:0}
.ratings button svg{width:50%;height:50%;stroke-width:1.8}
.ratings [data-swipe]{width:var(--major);border-color:#ff778990;color:#ff7789}
.ratings [data-swipe=right]{color:#5bf4bf;border-color:#5bf4bf90}
.ratings .close{stroke-width:2.5}
.ratings button:active{background:#ffffff30}
.profile:has(.ratings){--action-height:calc(var(--major) + clamp(13px,5vw,22px))}
.slides{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;overscroll-behavior-inline:contain;scrollbar-width:none}
.slides::-webkit-scrollbar{display:none}
.slide{position:relative;display:block;flex:0 0 100%;min-width:0;width:100%;aspect-ratio:4/3;max-height:50vh;scroll-snap-align:start;scroll-snap-stop:always;background:var(--panel);border:0;border-radius:0;padding:0}
.slide img,.slide video{display:block;width:100%;height:100%;object-fit:contain} .slide img[data-failed]{display:none}
.dots{position:absolute;z-index:3;top:8px;left:12px;right:12px;display:flex;gap:5px}
.dots button{position:relative;flex:1;min-width:0;min-height:36px;padding:0;border:0;background:none;color:white}
.dots button:after{content:'';position:absolute;top:10px;left:0;right:0;height:3px;border-radius:4px;background:#ffffff70;box-shadow:0 1px 4px #0009}
.dots button[aria-current=true]:after{background:white}
.dots button svg{position:absolute;top:17px;left:50%;width:14px;height:14px;transform:translateX(-50%);filter:drop-shadow(0 1px 2px #000)}
.caption{white-space:pre-wrap;overflow-wrap:anywhere} .profile p{margin:6px 0 0}
.actions{flex-wrap:wrap;margin-top:6px}
.actions button{flex:1;padding:5px 8px}
.composer{display:grid;gap:8px;margin-top:10px}
.composer textarea{resize:vertical;width:100%;min-height:104px;padding:10px;border-radius:10px;border:1px solid var(--line);color:var(--ink);background:var(--panel);font:inherit}
button.send{background:var(--accent);color:var(--active);font-weight:650}
.journal-sync{display:flex;flex-wrap:wrap;align-items:center;gap:8px}.journal-sync form{display:flex;flex-wrap:wrap;align-items:center;gap:7px}.journal-sync label{font-size:12px}.journal-sync input{width:70px;min-height:44px;padding:4px;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:8px;font:inherit}.journal-sync button{padding:0 10px;font-size:14px}.journal-sync [role=status]{color:var(--muted);font-size:12px}.journal-sync [role=status] svg{animation:sync-spin 1s linear infinite;margin-right:5px}@keyframes sync-spin{to{transform:rotate(360deg)}}@media(prefers-reduced-motion:reduce){.journal-sync [role=status] svg{animation:none}}
.journal-tools{margin-bottom:10px}
.journal-tools .journal-sync{padding:12px;background:var(--panel);border-radius:16px}
.journal-sync a{padding:0;font-size:14px}
.journal-sync p{margin:0}
.journal-progress{color:var(--muted);font-size:14px;margin:6px 0}
.journal-progress svg{animation:sync-spin 1s linear infinite}
header .icon{background:none;color:var(--ink);border:0}
header .icon[aria-expanded=true]{background:var(--panel);color:var(--accent)}
.search-box{display:flex;align-items:center;gap:10px;background:var(--panel);padding:0 15px;min-height:48px;color:var(--muted);border-radius:16px}
#journal-search{min-width:0;flex:1;min-height:44px;background:transparent;color:var(--ink);padding:0;border:0;font:inherit}
#journal-search::placeholder{color:var(--muted)}
.journal-counts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:14px 0 4px}
.journal-counts button{display:flex;justify-content:center;align-items:center;gap:7px;background:var(--panel);border:0;border-radius:25px;font-size:14px;min-height:40px}
.journal-counts button[aria-pressed=true]{background:var(--accent);color:var(--active);font-weight:600}
.journal-counts svg{width:18px;height:18px}
table{width:100%;border-collapse:collapse;table-layout:fixed}
td{padding:11px 0;border-bottom:1px solid var(--line);vertical-align:middle}
.person{gap:12px}
.avatar{flex:none;width:clamp(48px,15vw,66px);aspect-ratio:1;display:grid;place-items:center;overflow:hidden;padding:0;border:0;border-radius:50%;background:var(--panel)}
.avatar img{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 30%}
.person-text{min-width:0;flex:1;text-align:left;background:none;border:0;padding:0}
.person-text strong,.person-text small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.person-text strong{font-size:17px}
.person-text small{color:var(--muted);font-size:13px;margin-top:3px}
.choice{display:grid;place-items:center;border:0;width:44px;height:44px;border-radius:50%;background:var(--panel);color:var(--muted)}
[data-answer=liked] .choice{color:var(--heart)}
[data-answer=disliked] .choice{color:var(--no)}
.choice svg{width:24px;height:24px}
.repeat{scroll-margin-bottom:var(--dock-height,70px);margin-top:12px;padding:12px 14px;border-radius:17px;background:var(--panel)}
.repeat p{white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 10px}
.repeat small{color:var(--muted);display:block;font-size:13px}
.segments{display:flex;align-items:center;gap:6px;margin-top:10px;font-size:14px}
.segments button{min-width:44px;background:var(--control);border-radius:50%;border:0}
.segments button[aria-pressed=true]{background:var(--accent);color:var(--active)}
.segments .delete{margin-left:auto;background:none;color:var(--no)}
#journal-more{width:100%;margin-top:12px}
@media(max-width:350px){.segments{flex-wrap:wrap}.person{gap:8px}}
#lightbox{border:0;overflow:hidden;background:#101115;color:white;max-width:none;max-height:none;width:100%;height:100%;margin:0;padding:0}
#lightbox::backdrop{background:#08090d80}
.zoom-area{position:relative;width:100%;height:100%;overflow:hidden;touch-action:none}
#lightbox .neighbor{position:absolute;inset:0;pointer-events:none;background:#101115}
#lightbox .photo-counter,#lightbox .close-viewer{position:absolute;top:max(14px,env(safe-area-inset-top));z-index:3;background:#191a20cd;border:1px solid #ffffff47;color:#fff;backdrop-filter:blur(16px);border-radius:32px}
#lightbox .close-viewer{right:14px;display:grid;place-items:center;width:46px;height:46px;padding:0}
.close-viewer svg{width:24px;height:24px;stroke-width:1.9}
#lightbox .video{height:100%;max-height:none;aspect-ratio:auto;background:#101115}
#lightbox .video-controls{top:max(14px,env(safe-area-inset-top));right:68px}
.slide.video video{touch-action:none}
#lightbox [hidden]{display:none}
#lightbox img{display:block;width:100%;height:100%;object-fit:contain;user-select:none}
.photo-counter{left:14px;margin-top:6px;padding:6px 12px;font-size:14px;font-weight:600;pointer-events:none}
.photo-counter:empty{display:none}

.profile .slide .intermediate,.profile .slide .original{position:absolute;inset:0;height:100%;width:100%;object-fit:cover;object-position:50% 40%;opacity:0;transition:opacity .24s ease}
.profile .slide .intermediate.ready,.profile .slide .original.ready{opacity:1}
.profile .slide .preview{position:absolute;inset:0;height:100%;width:100%;object-fit:cover;filter:blur(14px) brightness(.8);transform:scale(1.08)}
.profile .slide:has(.original:not(.ready)):after{content:"";position:absolute;z-index:1;left:calc(50% - 14px);top:calc(50% - 14px);width:28px;height:28px;border:2px solid #ffffff55;border-top-color:white;border-radius:100%;animation:sync-spin 1s linear infinite;pointer-events:none}
.profile .slide:has(.original[data-failed],.intermediate.ready):after{display:none}
.profile .slide video{position:relative;visibility:hidden;object-fit:contain}
.profile .slide video.ready{visibility:visible;cursor:zoom-in}
body:has(.video.expanded){overflow:hidden}
.profile .slide.expanded video{position:fixed;inset:0;width:100%;height:100%;z-index:10;background:#080a10;cursor:zoom-out;touch-action:none}
.gallery .slide.expanded .video-controls{position:fixed;top:max(10px,env(safe-area-inset-top));z-index:12}
.profile .slide.expanded .video-status{position:fixed;z-index:12}
.video-controls .collapse-video{display:none}
.expanded .video-controls .collapse-video{display:grid}
.slide .replay{display:grid;place-items:center;position:absolute;inset:0;margin:auto;width:64px;height:64px;z-index:2;border-radius:50%;background:#10141cdb;color:white}
.slide .replay[hidden]{display:none}
.slide.expanded .replay{position:fixed;z-index:11}
.slide .replay svg{width:32px;height:32px}
.video-status{position:absolute;z-index:1;top:44%;left:50%;translate:-50% -50%;width:max-content;max-width:calc(100% - 32px);display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:8px;padding:8px 12px;border:1px solid var(--line);border-radius:14px;background:var(--panel);color:var(--ink);font-size:13px;text-align:center}
.video-status[hidden],.video-status button[hidden]{display:none}
.video-status button{min-height:44px;padding:0 10px;color:var(--accent)}
.video-status[data-loading=true]:before{content:"";width:16px;height:16px;border:2px solid var(--line);border-top-color:var(--accent);border-radius:50%;animation:sync-spin 1s linear infinite}
.video-controls{position:absolute;z-index:2;inset:8px 12px auto;display:flex;align-items:center;gap:6px;min-height:48px;padding:0 4px;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:14px}
.gallery:has(.dots) .video-controls{top:48px}
.video-controls[hidden]{display:none}
.video-controls button{display:grid;place-items:center;min-height:46px;width:44px;flex:none;border:0;background:transparent;color:var(--accent)}
.video-controls button[data-playing=true] .play,.video-controls button[data-playing=false] .pause,.video-controls button[aria-pressed=true] .volume,.video-controls button[aria-pressed=false] .volume-off{display:none}
.video-progress{appearance:none;min-width:0;flex:1;height:44px;margin:0 4px;cursor:pointer;background:transparent;touch-action:none}
.video-progress::-webkit-slider-runnable-track{height:4px;border-radius:4px;background:linear-gradient(to right,var(--accent) var(--played,0%),var(--line) var(--played,0%))}
.video-progress::-webkit-slider-thumb{appearance:none;width:12px;height:12px;margin-top:-4px;border-radius:50%;background:var(--accent)}
.video-progress:disabled{opacity:.55;cursor:default}
.profile-overlay{position:absolute;z-index:1;bottom:var(--action-height,0px);left:0;right:0;padding:0 5.3% clamp(12px,4vw,20px);color:white;pointer-events:none;white-space:pre-wrap;overflow-wrap:anywhere;text-shadow:0 1px 5px #0008}
.profile-identity h2{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;margin:0;font-size:clamp(28px,8.8vw,40px);font-weight:750;line-height:1.12;letter-spacing:-.04em}
.profile-identity .age{font-weight:400}
.profile-identity .city{display:flex;align-items:center;gap:4px;font-size:15px;margin-top:7px}
.city svg{width:17px;height:17px}
.profile-bio a{color:inherit;text-decoration:underline}
.profile-bio{max-height:min(17vh,145px);overflow:auto;margin-top:8px;font-size:clamp(15px,4.1vw,18px);touch-action:pan-y;pointer-events:auto}
@media(max-height:520px){:root{--major:48px}.ratings{padding-bottom:8px}.profile:has(.ratings){--action-height:56px}.profile-identity h2{font-size:23px}.profile-bio{max-height:42px}.profile-overlay{padding-bottom:6px}nav{min-height:48px}.profile-identity .city,.profile-bio{margin-top:3px}}
#dock::before{content:"";position:absolute;bottom:100%;left:50%;width:100vw;height:74px;transform:translateX(-50%);pointer-events:none;background:linear-gradient(to bottom,transparent,color-mix(in srgb,var(--swipe-tint,transparent) 43%,transparent) calc(100% - 3px),var(--swipe-tint,transparent) calc(100% - 3px));opacity:var(--swipe-glow,0);transition:opacity .16s ease}
#dock[data-auto-feedback=like]{--swipe-tint:#31b67dcb}
#dock[data-auto-feedback=dislike]{--swipe-tint:#e85a73cc}
#dock[data-auto-feedback]::before{animation:auto-glow .52s ease-out}
@keyframes auto-glow{0%,24%{opacity:.95}100%{opacity:0}}
.like-pop{position:fixed;inset:0;z-index:4;display:grid;place-items:center;pointer-events:none;color:#31b67d}
.auto-pop{position:fixed;inset:0;z-index:4;display:grid;place-items:center;pointer-events:none;color:#fff}.auto-pop svg{width:68px;height:68px;padding:12px;border-radius:50%;background:#202e28bd;animation:auto-arrow .5s both}@keyframes auto-arrow{0%{opacity:0;transform:translateX(-24px) scale(.85)}32%{opacity:1;transform:translateX(0) scale(1)}64%{opacity:1}100%{opacity:0;transform:translateX(34px)}}@media(prefers-reduced-motion:reduce){.auto-pop svg{animation:heart-static .3s both}}
.like-pop[hidden]{display:none}.like-pop svg{width:82px;height:82px;filter:drop-shadow(0 5px 12px #18242169);animation:heart-hop .48s both}
@keyframes heart-hop{0%{opacity:0;transform:scale(.45)}30%{opacity:1;transform:scale(1.19)}51%{transform:scale(.95)}69%{transform:scale(1.04)}85%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(1)}}
@media(prefers-reduced-motion:reduce){.like-pop svg{animation:heart-static .24s both}@keyframes heart-static{0%,100%{opacity:0}20%,80%{opacity:1}}}
@media(prefers-reduced-motion:reduce){.profile .slide:after{animation:none!important}}
[data-swipe-card]{position:relative;touch-action:pan-y}[data-swipe-card] .slides{overflow-x:hidden;touch-action:pinch-zoom}
body{overflow-x:hidden}
.refresh-profile{display:flex;align-items:center;justify-content:center;gap:8px;margin:6px auto;padding:0 16px}
.bot-row{display:flex;gap:5px;margin-top:6px}.bot-row button{flex:1;min-width:0;overflow-wrap:anywhere}

@media(prefers-reduced-motion:reduce){*,*::after{transition:none!important}}
"""

GALLERY_JS = """
const dock = document.querySelector('#dock');
const nav = dock.querySelector('nav');
let pending, busy, disposePage;
async function navigate(url, action, background = false) {
  const request = new AbortController();
  pending?.abort();
  pending = request;
  const options = {signal:request.signal};
  if (action) {
    options.method = 'POST';
    options.body = new URLSearchParams({action});
  }
  try {
    const response = await fetch(url, options);
    if (!response.ok) throw Error('Page unavailable');
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    if (pending !== request) return;
    const footer = page.querySelector('#dock');
    const nextNav = footer?.querySelector('nav');
    if (!nextNav || !page.querySelector('main') || !page.querySelector('#lightbox')) throw Error('Invalid page');
    // Theme changes preserve the current media position, journal filters and message draft.
    const themeOnly = action?.startsWith('theme:');
    if (!themeOnly) {
      if (background && busy()) return;
      disposePage();
      if (url !== location.href) history.pushState(null, '', url);
      document.title = page.title;
      for (const selector of ['.like-pop', 'main', '#lightbox']) {
        document.querySelector(selector).replaceWith(page.querySelector(selector));
      }
      while (nav.previousSibling) nav.previousSibling.remove();
      nextNav.remove();
      nav.before(...footer.childNodes);
      dock.style.cssText = '';
      delete dock.dataset.autoFeedback;
      if (footer.dataset.autoFeedback) dock.dataset.autoFeedback = footer.dataset.autoFeedback;
      if (!background) window.scrollTo(0, 0);
    }
    document.documentElement.dataset.theme = page.documentElement.dataset.theme;
    nav.replaceChildren(...nextNav.childNodes);
    if (!themeOnly) mountPage();
  } catch (error) {
    // Fall back to the normal GET without resubmitting a command.
    if (!request.signal.aborted) location.replace(url);
  } finally {
    if (pending === request) pending = null;
  }
}
nav.addEventListener('click', event => {
  const link = event.target.closest('a');
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  if (busy()) return;
  const refresh = link.href === location.href && link.hasAttribute('data-refresh');
  navigate(link.href, refresh ? 'refresh' : null);
});
nav.addEventListener('submit', event => {
  if (!event.submitter) return;
  event.preventDefault();
  if (!busy()) navigate(location.href, event.submitter.value);
});
window.addEventListener('popstate', () => navigate(location.href));

// These listeners and observers belong only to the current view.
function mountPage() {
const lifetime = new AbortController();
const {signal} = lifetime;
function fitProfile() {
  document.documentElement.style.setProperty('--dock-height', dock.offsetHeight + 'px');
  const media = document.querySelector('.profile .slides');
  if (!media) return;
  // CSS transforms change the bounding rectangle during a swipe, but not the layout offsets.
  let top = 0;
  for (let element = media; element; element = element.offsetParent) top += element.offsetTop;
  const available = window.innerHeight - dock.offsetHeight - top;
  document.documentElement.style.setProperty('--photo-height', Math.max(210, Math.floor(available)) + 'px');
}
const layoutObserver = new ResizeObserver(fitProfile);
layoutObserver.observe(dock);
const header = document.querySelector('header');
if (header) layoutObserver.observe(header);
const notice = document.querySelector('#status');
if (notice) {
  layoutObserver.observe(notice);
  if (document.querySelector('.gallery') && !notice.hidden && !notice.dataset.persistent) {
    setTimeout(() => { notice.hidden = true; }, 2500);
  }
}
window.addEventListener('resize', fitProfile, {signal});
fitProfile();
document.querySelector('.composer textarea')?.scrollIntoView({block:'center'});
const slides = document.querySelector('.slides');
const dots = [...document.querySelectorAll('.dots button')];
if (slides && dots.length) {
  slides.addEventListener('scroll', () => {
    const index = Math.round(slides.scrollLeft / slides.clientWidth);
    dots.forEach((dot, i) => dot.setAttribute('aria-current', String(i === index)));
  }, {passive: true});
  dots.forEach((dot, i) => dot.addEventListener('click', () => selectSlide(i)));
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function mediaBlob(path, requestSignal = signal) {
  const thumbnail = String(path).includes("kind=thumb");
  for (let attempt = 0; attempt < 80; attempt++) {
    const response = await fetch(path, {signal: requestSignal});
    if (response.status === 202) {
      await pause(!thumbnail && attempt < 6 ? 45 : 150);
      continue;
    }
    if (response.status === 204 || !response.ok) throw Error('Медиа недоступно');
    return response.blob();
  }
  throw Error('Telegram долго загружает медиа');
}
async function mediaUrl(path) {
  const blob = await mediaBlob(path);
  return signal.aborted ? '' : URL.createObjectURL(blob);
}
const imageRequests = new WeakMap();
function loadImage(image) {
  thumbnails.unobserve(image);
  if (imageRequests.has(image)) return imageRequests.get(image);
  const request = mediaUrl(image.dataset.media).then(url => {
    if (signal.aborted || !image.isConnected) {
      if (url) URL.revokeObjectURL(url);
      return '';
    }
    delete image.dataset.failed;
    image.addEventListener('load', () => image.classList.add('ready'), {once: true});
    image.src = url;
    return url;
  }).catch(() => {
    imageRequests.delete(image);
    image.dataset.failed = '';
    return '';
  });
  imageRequests.set(image, request);
  return request;
}
const thumbnails = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.isIntersecting) loadImage(entry.target);
  }
}, {rootMargin: '64px'});
document.querySelectorAll('img[data-media]').forEach(image => thumbnails.observe(image));

const galleryItems = slides ? [...slides.children] : [];
function wrap(index, count) {
  return (index + count) % count;
}
function currentSlide() {
  return Math.round(slides.scrollLeft / slides.clientWidth);
}
function selectSlide(index) {
  const from = currentSlide();
  const to = wrap(index, galleryItems.length);
  if (from === to) return;
  const previous = galleryItems[from], next = galleryItems[to];
  for (const item of galleryItems) item.getAnimations().forEach(animation => animation.cancel());
  // Jump directly to the new slot, then animate just the adjacent pair, even on wrap.
  slides.style.scrollSnapType = 'none';
  slides.scrollTo({left: to * slides.clientWidth, behavior: 'instant'});
  if (lightbox.open || matchMedia('(prefers-reduced-motion: reduce)').matches) {
    slides.style.scrollSnapType = '';
    return;
  }
  const direction = Math.sign(index - from);
  const options = {duration:160, easing:'cubic-bezier(.22,.75,.22,1)'};
  const shift = pages => ({transform:'translateX(' + pages * 100 + '%)'});
  previous.animate([shift(to - from), shift(to - from - direction)], options);
  const animation = next.animate([shift(direction), shift(0)], options);
  animation.onfinish = () => { slides.style.scrollSnapType = ''; };
}

const lightbox = document.querySelector('#lightbox');
const zoom = lightbox.querySelector('.zoom-area');
const full = zoom.querySelector('img');
const journalVideo = lightbox.querySelector('video');
const mediaStatus = lightbox.querySelector('.viewer-status');
let viewerRequest;
const counter = lightbox.querySelector('output:not(.viewer-status)');
let currentPhoto = 0, photoList = [], journalPhoto = false;
let pageAnimation = null;
const neighbor = document.createElement('img');
neighbor.className = 'neighbor';
neighbor.alt = '';
neighbor.hidden = true;
lightbox.append(neighbor);
let dragDistance = 0;
function dragPhoto(distance) {
  const index = currentPhoto + (distance < 0 ? 1 : -1);
  const target = photoList.length > 1 && photoList[wrap(index, photoList.length)];
  dragDistance = target ? distance : distance * .18;
  zoom.style.transform = 'translateX(' + dragDistance + 'px)';
  neighbor.hidden = !target || !distance;
  if (neighbor.hidden) return;
  const preview = target.closest('.slide')?.querySelector('.intermediate.ready') || target.closest('.slide')?.querySelector('.preview');
  const source = target.naturalWidth ? target.src : preview?.src;
  if (source && neighbor.src !== source) neighbor.src = source;
  if (!source) neighbor.removeAttribute('src');
  neighbor.style.transform = 'translateX(' + (distance - Math.sign(distance) * zoom.clientWidth) + 'px)';
}
function resetDrag() {
  dragDistance = 0;
  zoom.style.transform = '';
  neighbor.hidden = true;
  neighbor.removeAttribute('src');
}
let scale = 1, offsetX = 0, offsetY = 0, opened = 0;
const fingers = new Map();
let pinchStart = null;
function drawZoom() {
  const boundX = zoom.clientWidth * (scale - 1) / 2;
  const boundY = zoom.clientHeight * (scale - 1) / 2;
  offsetX = Math.max(-boundX, Math.min(boundX, offsetX));
  offsetY = Math.max(-boundY, Math.min(boundY, offsetY));
  full.style.transform = 'translate(' + offsetX + 'px,' + offsetY + 'px) scale(' + scale + ')';
}
function showPhoto(index) {
  if (index < 0 || index >= photoList.length) return;
  currentPhoto = index;
  const image = photoList[index];
  const token = ++opened;
  scale = 1;
  offsetX = offsetY = 0;
  drawZoom();
  counter.textContent = photoList.length > 1 ? (index + 1) + ' / ' + photoList.length : '';
  if (full.src.startsWith('blob:') && ![...document.images].some(img => img !== full && img.src === full.src)) {
    URL.revokeObjectURL(full.src);
  }
  full.removeAttribute('src');
  const preview = image.closest('.slide')?.querySelector('.intermediate.ready') || image.closest('.slide')?.querySelector('.preview');
  if (image.naturalWidth) full.src = image.src;
  else if (preview?.src) full.src = preview.src;
  if (journalPhoto) {
    viewerRequest?.abort();
    viewerRequest = new AbortController();
    const source = new URL(image.dataset.media, location.href);
    source.searchParams.set('kind', 'original');
    mediaStatus.textContent = 'Загрузка медиа…';
    mediaBlob(source, viewerRequest.signal).then(blob => {
      if (!lightbox.open || opened !== token) return;
      mediaStatus.textContent = '';
      if (blob.type === 'application/x-leo-video') {
        zoom.hidden = true;
        journalVideo.dataset.video = image.dataset.video;
        journalVideo.parentElement.hidden = false;
        videoObserver.observe(journalVideo.parentElement);
      } else {
        full.src = URL.createObjectURL(blob);
      }
    }).catch(() => {
      if (lightbox.open && opened === token) mediaStatus.textContent = 'Медиа не загрузилось';
    });
  } else {
    if (!image.naturalWidth) {
      loadImage(image).then(url => {
        if (url && lightbox.open && opened === token) full.src = url;
      });
    }
    for (const step of [-1, 1]) {
      const next = photoList[wrap(index + step, photoList.length)];
      if (next !== image && !next.naturalWidth) loadImage(next);
    }
  }
}
async function turnPhoto(index) {
  if (pageAnimation) return;
  const direction = index - currentPhoto;
  // Keep the gesture direction when crossing the first/last boundary.
  index = wrap(index, photoList.length);
  const move = index !== currentPhoto;
  if (!move && !dragDistance) return;
  if (move && !dragDistance) dragPhoto(-Math.sign(direction));
  const destination = move ? -Math.sign(direction) * zoom.clientWidth : 0;
  const options = {duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 210,
                   easing:'cubic-bezier(.22,.75,.22,1)',fill:'forwards'};
  const slideBy = (element, distance) => element.animate([
    {transform:element.style.transform}, {transform:'translateX(' + distance + 'px)'}
  ], options);
  const other = neighbor.hidden ? null : slideBy(neighbor, move ? 0 : -Math.sign(dragDistance) * zoom.clientWidth);
  const animation = pageAnimation = slideBy(zoom, destination);
  try {
    await animation.finished;
    if (lightbox.open && move) {
      showPhoto(index);
      const slideIndex = galleryItems.indexOf(photoList[index].closest('.slide'));
      if (slideIndex >= 0) selectSlide(slideIndex);
    }
  } catch {
    // The viewer was closed during the transition.
  } finally {
    other?.cancel();
    animation.cancel();
    resetDrag();
    pageAnimation = null;
  }
}
document.querySelector('main').addEventListener('click', event => {
  const button = event.target.closest('[data-open]');
  if (!button) return;
  const image = button.querySelector('img.original') || button.querySelector('img');
  journalPhoto = button.classList.contains('avatar');
  if (!journalPhoto && event.detail !== 0 && galleryItems.length > 1) {
    const box = slides.getBoundingClientRect();
    const part = (event.clientX - box.left) / box.width;
    const index = currentSlide();
    if (part < .25 || part > .75) {
      const next = index + (part < .25 ? -1 : 1);
      selectSlide(next);
      return;
    }
  }
  photoList = journalPhoto ? [image] : [...slides.querySelectorAll('[data-open] img.original')];
  lightbox.showModal();
  visibleVideos.forEach(video => { video.pause(); delete video.dataset.started; });
  showPhoto(photoList.indexOf(image));
});
// Cancel the native fling before it can consume the next tap in WebView.
function preventFling(event) {
  if (event.cancelable) event.preventDefault();
}
// Track dismissal independently of the media's pinch transform.
function dismissMotion(surface) {
  let returning;
  function reset(animate = false) {
    returning?.cancel();
    const {translate, scale, opacity} = surface.style;
    if (animate && translate && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      returning = surface.animate([{translate, scale, opacity},
        {translate:'0px 0px', scale:'1', opacity:1}], {duration:160, easing:'ease-out'});
    }
    surface.style.translate = surface.style.scale = surface.style.opacity = '';
  }
  function drag(point, dx, dy) {
    if (!point.dismiss && (Math.abs(dy) < 12 || Math.abs(dy) <= Math.abs(dx) * 1.3)) return false;
    returning?.cancel();
    point.dismiss = true;
    const distance = Math.min(1, Math.abs(dy) / (innerHeight * .55));
    surface.style.translate = '0px ' + dy + 'px';
    surface.style.scale = String(1 - distance * .12);
    surface.style.opacity = String(1 - distance * .5);
    return true;
  }
  function finish(point, event) {
    const dy = Math.abs(event.clientY - point.startY);
    const close = event.type === 'pointerup' && dy > 85 && dy > Math.abs(event.clientX - point.startX) * 1.25;
    reset(!close);
    return close;
  }
  return {drag, finish, reset};
}
const photoMotion = dismissMotion(lightbox);
zoom.addEventListener('touchmove', preventFling, {passive:false});
zoom.addEventListener('pointerdown', event => {
  if (pageAnimation) return;
  zoom.setPointerCapture(event.pointerId);
  if (dragDistance) resetDrag();
  photoMotion.reset();
  fingers.set(event.pointerId, {x: event.clientX, y: event.clientY, startX: event.clientX,
    startY: event.clientY, originX: offsetX,
    moved: fingers.size > 0});

  if (fingers.size === 2) {
    const [a, b] = [...fingers.values()];
    a.moved = b.moved = a.pinched = b.pinched = true;
    pinchStart = {distance: Math.hypot(a.x - b.x, a.y - b.y), scale,
                  x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, offsetX, offsetY};
  }
});
zoom.addEventListener('pointermove', event => {
  const finger = fingers.get(event.pointerId);
  if (!finger) return;
  const dx = event.clientX - finger.x, dy = event.clientY - finger.y;
  if (!finger.moved && Math.hypot(dx, dy) < 5) return;
  finger.x = event.clientX;
  finger.y = event.clientY;
  finger.moved = true;
  if (fingers.size === 2 && pinchStart) {
    const [a, b] = [...fingers.values()];
    scale = Math.max(1, Math.min(5, pinchStart.scale * Math.hypot(a.x - b.x, a.y - b.y) / Math.max(1, pinchStart.distance)));
    offsetX = pinchStart.offsetX + (a.x + b.x) / 2 - pinchStart.x;
    offsetY = pinchStart.offsetY + (a.y + b.y) / 2 - pinchStart.y;
  } else if (!dragDistance && !finger.pinched &&
             photoMotion.drag(finger, finger.x - finger.startX, finger.y - finger.startY)) {
    return;
  } else if (fingers.size === 1 && !finger.pinched && !finger.dismiss && (scale > 1 || photoList.length > 1)) {
    const bound = zoom.clientWidth * (scale - 1) / 2;
    const travel = event.clientX - finger.startX;
    const proposed = finger.originX + travel;
    offsetX = Math.max(-bound, Math.min(bound, proposed));
    offsetY += dy;
    const excess = proposed - offsetX;
    if (dragDistance || Math.abs(travel) > Math.abs(event.clientY - finger.startY) * 1.25) {
      dragPhoto(excess);
    }
  }
  drawZoom();
});
function finishZoom(event) {
  const finger = fingers.get(event.pointerId);
  fingers.delete(event.pointerId);
  pinchStart = null;
  if (!finger) return;
  if (!finger.pinched && finger.dismiss) {
    if (photoMotion.finish(finger, event)) lightbox.close();
    return;
  }
  if (dragDistance) {
    const commit = event.type === 'pointerup' && !finger.pinched && !finger.dismiss &&
        Math.abs(dragDistance) >= Math.min(60, zoom.clientWidth * .16);
    turnPhoto(currentPhoto - (commit ? Math.sign(dragDistance) : 0));
    return;
  }
  zoom.style.transform = '';
  if (event.type !== 'pointerup' || finger.pinched || finger.moved) return;
  const box = zoom.getBoundingClientRect();
  const part = (event.clientX - box.left) / box.width;
  if (part < .25) turnPhoto(currentPhoto - 1);
  else if (part > .75) turnPhoto(currentPhoto + 1);
  else {
    scale = scale > 1 ? 1 : 2;
    drawZoom();
  }
}
zoom.addEventListener('pointerup', finishZoom);
zoom.addEventListener('pointercancel', finishZoom);
const closeViewer = lightbox.querySelector('.close-viewer');
closeViewer.addEventListener('click', () => lightbox.close());
closeViewer.addEventListener('touchend', event => {
  // A fling can suppress the next synthesized click in WebView.
  event.preventDefault();
  const touch = event.changedTouches[0];
  if (closeViewer.contains(document.elementFromPoint(touch.clientX, touch.clientY))) lightbox.close();
}, {passive: false});
lightbox.addEventListener('close', () => {
  if (lightbox.open) return;
  if (pageAnimation) pageAnimation.cancel();
  resetDrag();
  photoMotion.reset();
  opened++;
  viewerRequest?.abort();
  viewerRequest = null;
  if (journalVideo && !journalVideo.parentElement.hidden) {
    videoObserver.unobserve(journalVideo.parentElement);
    visibleVideos.delete(journalVideo);
    videoControllers.get(journalVideo)();
    journalVideo.removeAttribute('src');
    journalVideo.load();
    journalVideo.parentElement.hidden = true;
  }
  zoom.hidden = false;
  mediaStatus.textContent = '';
  pinchStart = null;
  fingers.clear();
  const url = full.src;
  if (url.startsWith('blob:') && ![...document.images].some(img => img !== full && img.src === url)) URL.revokeObjectURL(url);
  full.removeAttribute('src');
});

let swipeInProgress = false;
const card = document.querySelector('[data-swipe-card]');
if (card) {
  const heart = document.querySelector(".like-pop");
  let gesture, preventClick = false, sending = false;
  card.closest('form').addEventListener('submit', event => {
    if (sending && !event.submitter?.dataset.swipe) event.preventDefault();
  });
  card.addEventListener('pointerdown', event => {
    if (!event.isPrimary && gesture && event.target.closest('video')) {
      endSwipe({type: 'pointercancel', pointerId: gesture.id});
    }
    if (sending || event.button !== 0 || !event.isPrimary || card.querySelector('.expanded')) return;
    preventClick = false;
    if (event.target.closest('.ratings,.dots,.profile-bio,.video-controls,.video-status button,.replay')) return;
    swipeInProgress = true;
    gesture = {id: event.pointerId, x: event.clientX, y: event.clientY, dx: 0, dragging: false};
  });
  card.addEventListener('pointermove', event => {
    if (!gesture || gesture.id !== event.pointerId) return;
    const dx = event.clientX - gesture.x, dy = event.clientY - gesture.y;
    if (!gesture.dragging) {
      if (Math.abs(dx) < 12 || Math.abs(dx) <= Math.abs(dy) * 1.25) return;
      gesture.dragging = true;
      delete dock.dataset.autoFeedback;
      card.setPointerCapture(event.pointerId);
      card.style.transition = 'none';
    }
    gesture.dx = dx;
    const angle = Math.max(-12, Math.min(12, dx / 22));
    card.style.transform = `translateX(${dx}px) rotate(${angle}deg)`;
    const strength = Math.min(1, Math.abs(dx) / 100);
    dock.style.setProperty('--swipe-tint', dx > 0 ? '#31b67dcb' : '#e85a73cc');
    dock.style.setProperty('--swipe-glow', strength);
  });
  function submitReaction(action) {
    if (sending) return;
    const direction = action.dataset.swipe;
    swipeInProgress = true;
    delete dock.dataset.autoFeedback;
    dock.style.setProperty('--swipe-tint', direction === 'right' ? '#31b67dcb' : '#e85a73cc');
    dock.style.setProperty('--swipe-glow', 1);
    card.querySelector('.ratings').style.pointerEvents = 'none';
    sending = true;
    card.style.transition = 'transform 140ms ease-out';
    const sign = direction === "right" ? 1 : -1;
    card.style.transform = `translateX(${sign * 115}vw) rotate(${sign * 12}deg)`;
    let delay = 145;
    if (direction === 'right') {
      heart.hidden = false;
      delay = matchMedia('(prefers-reduced-motion: reduce)').matches ? 250 : 485;
    }
    setTimeout(() => {
      card.querySelectorAll('video[data-video]').forEach(video => {
        videoObserver.unobserve(video.parentElement);
        visibleVideos.delete(video);
        videoControllers.get(video)();
        video.removeAttribute('src');
        video.load();
      });
      action.form.requestSubmit(action);
    }, delay);
  }
  card.querySelectorAll('[data-swipe]').forEach(action => {
    action.addEventListener('click', event => {
      event.preventDefault();
      submitReaction(action);
    });
  });
  function endSwipe(event) {
    if (!gesture || gesture.id !== event.pointerId) return;
    const {dx, dragging} = gesture;
    gesture = null;
    if (!dragging) { swipeInProgress = false; return; }
    preventClick = true;
    const direction = dx > 0 ? 'right' : 'left';
    const action = document.querySelector('[data-swipe="' + direction + '"]');
    if (event.type === 'pointerup' && action && Math.abs(dx) >= Math.max(68, innerWidth * .22)) {
      submitReaction(action);
    } else {
      card.style.transition = 'transform 150ms ease-out';
      card.style.transform = '';
      dock.style.removeProperty('--swipe-tint');
      dock.style.removeProperty('--swipe-glow');
      swipeInProgress = false;
    }
  }
  card.addEventListener('pointerup', endSwipe);
  card.addEventListener('pointercancel', endSwipe);
  card.addEventListener('click', event => {
    if (preventClick && event.target.closest('[data-open]')) {
      preventClick = false;
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }, true);
}

const search = document.querySelector('#journal-search');
if (search) {
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(today.getDate() - 1);
  const dateFormat = new Intl.DateTimeFormat('ru', {day:'numeric', month:'short', year:'numeric'});
  const timeFormat = new Intl.DateTimeFormat('ru', {dateStyle:'short', timeStyle:'medium'});
  function localize(time) {
    const date = new Date(time.dateTime);
    if (!Number.isFinite(date.getTime())) return;
    if (time.closest('.repeat')) time.textContent = timeFormat.format(date);
    else if (date.toDateString() === today.toDateString()) time.textContent = 'Сегодня';
    else if (date.toDateString() === yesterday.toDateString()) time.textContent = 'Вчера';
    else time.textContent = dateFormat.format(date);
    time.title = timeFormat.format(date);
  }
  document.querySelectorAll('time[datetime]').forEach(localize);
  const options = document.querySelector('#journal-options');
  const tools = document.querySelector('#journal-tools');
  options.addEventListener('click', () => {
    tools.hidden = !tools.hidden;
    options.setAttribute('aria-expanded', String(!tools.hidden));
  });
  document.querySelector('.table-wrap').addEventListener('click', event => {
    const trigger = event.target.closest('button[aria-controls]');
    if (!trigger) return;
    const entry = document.getElementById(trigger.getAttribute('aria-controls'));
    entry.hidden = !entry.hidden;
    trigger.closest('.person').querySelectorAll('[aria-controls]').forEach(button => {
      button.setAttribute('aria-expanded', String(!entry.hidden));
    });
    if (!entry.hidden) entry.scrollIntoView({block:'nearest'});
  });
  const filters = [...document.querySelectorAll('[data-filter]')];
  const journal = document.querySelector('.journal');
  const body = journal.querySelector('tbody');
  const more = document.querySelector('#journal-more');
  const empty = document.querySelector('#no-results');
  let selected = 0, request, timer, start;
  function cancelRows() {
    clearTimeout(timer);
    request?.abort();
  }
  signal.addEventListener('abort', cancelRows, {once:true});
  async function loadRows(append = false, direction = 0) {
    cancelRows();
    const current = request = new AbortController();
    const params = new URLSearchParams({filter:filters[selected].dataset.filter, q:search.value.trim(),
                                        offset:append ? body.rows.length : 0});
    more.disabled = true;
    try {
      const response = await fetch(more.dataset.url + '?' + params, {signal:current.signal});
      if (!response.ok) throw Error();
      const page = await response.json();
      if (current.signal.aborted) return;
      if (!append) {
        body.querySelectorAll('img').forEach(image => {
          thumbnails.unobserve(image);
          if (image.src.startsWith('blob:')) URL.revokeObjectURL(image.src);
        });
        body.replaceChildren();
      }
      const batch = document.createElement('tbody');
      batch.innerHTML = page.html;
      batch.querySelectorAll('time').forEach(localize);
      batch.querySelectorAll('img[data-media]').forEach(image => thumbnails.observe(image));
      body.append(...batch.children);
      more.hidden = !page.more;
      empty.hidden = body.rows.length > 0;
      if (direction && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
        body.parentElement.animate([{transform:'translateX(' + direction * 38 + 'px)', opacity:.45},
                                    {transform:'none',opacity:1}], {duration:165,easing:'ease-out'});
      }
    } catch (error) {
      if (current.signal.aborted) return;
      more.hidden = false;
      more.textContent = 'Повторить загрузку';
      more.dataset.retry = append ? 'append' : 'reset';
      return;
    } finally {
      if (current === request) more.disabled = false;
    }
    delete more.dataset.retry;
    more.textContent = 'Показать ещё';
  }
  more.addEventListener('click', () => loadRows(more.dataset.retry !== 'reset'));
  search.addEventListener('input', () => {
    cancelRows();
    timer = setTimeout(() => loadRows(), 120);
  });
  function select(index) {
    if (!filters[index] || selected === index) return;
    const direction = Math.sign(index - selected);
    selected = index;
    filters.forEach((item, i) => item.setAttribute('aria-pressed', String(i === index)));
    window.scrollTo(0, 0);
    loadRows(false, direction);
  }
  filters.forEach((button, i) => button.addEventListener('click', () => select(i)));
  journal.addEventListener('pointerdown', event => {
    start = null;
    if (!event.isPrimary || event.button !== 0 || event.target.closest('input,header,.journal-tools,.segments,a')) return;
    start = {id:event.pointerId, x:event.clientX, y:event.clientY};
  });
  journal.addEventListener('touchmove', event => {
    if (start?.drag) preventFling(event);
  }, {passive:false});
  journal.addEventListener('pointermove', event => {
    if (start?.id !== event.pointerId || start.drag) return;
    const dx = Math.abs(event.clientX - start.x), dy = Math.abs(event.clientY - start.y);
    if (dy > 12 && dy > dx) start = null;
    else if (dx > 12 && dx > dy * 1.4) {
      start.drag = true;
      journal.setPointerCapture(event.pointerId);
    }
  });
  journal.addEventListener('pointercancel', () => { start = null; });
  journal.addEventListener('pointerup', event => {
    if (start?.id !== event.pointerId) return;
    const dx = event.clientX - start.x;
    if (start.drag && Math.abs(dx) >= 55 && Math.abs(dx) > Math.abs(event.clientY - start.y) * 1.3) {
      select(selected - Math.sign(dx));
    }
    start = null;
  });
}
const visibleVideos = new Set();
const videoControllers = new Map();
const playVisible = () => visibleVideos.forEach(video => videoControllers.get(video)());
const videoObserver = new IntersectionObserver(entries => {
  // Observe the stationary slide, so a scaled video stays active at any zoom.
  entries.forEach(({target, isIntersecting, intersectionRatio}) => {
    if (signal.aborted || target.hidden) return;
    const video = target.querySelector('video');
    if (!isIntersecting || intersectionRatio < .55) {
      visibleVideos.delete(video);
      videoControllers.get(video)();
      return;
    }
    visibleVideos.add(video);
    if (!video.src) video.src = video.dataset.video;
  });
  playVisible();
}, {threshold: [.55]});
function bindVideoGestures(video, collapse) {
  const slide = video.parentElement;
  const journal = video === journalVideo;
  const expanded = () => journal || slide.classList.contains('expanded');
  const points = new Map();
  const motion = dismissMotion(journal ? lightbox : video);
  let factor = 1, x = 0, y = 0, pinch = null, moved = false;
  function reset() {
    motion.reset();
    points.clear();
    pinch = null;
    factor = 1;
    x = y = 0;
    video.style.transform = '';
  }
  function close() {
    if (journal) lightbox.close();
    else slide.classList.remove('expanded');
    reset();
  }
  if (journal) lightbox.addEventListener('close', reset);
  collapse.addEventListener('click', close);
  video.addEventListener('click', event => {
    if (journal || swipeInProgress || (event.detail && moved)) return;
    if (expanded()) close();
    else slide.classList.add('expanded');
  });
  video.addEventListener('touchmove', preventFling, {passive:false});
  video.addEventListener('pointerdown', event => {
    if (event.button !== 0 || points.size >= 2) return;
    motion.reset();
    if (!points.size) moved = false;
    points.set(event.pointerId, {x:event.clientX, y:event.clientY, startX:event.clientX,
                                 startY:event.clientY, originX:x, originY:y});
    if (expanded()) video.setPointerCapture(event.pointerId);
    if (points.size !== 2) return;
    moved = true;
    if (!journal) slide.classList.add('expanded');
    for (const id of points.keys()) video.setPointerCapture(id);
    const [a, b] = points.values();
    a.pinched = b.pinched = true;
    pinch = {distance: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)), factor,
             x:(a.x + b.x)/2, y:(a.y + b.y)/2, offsetX:x, offsetY:y};
  });
  video.addEventListener('pointermove', event => {
    const point = points.get(event.pointerId);
    if (!point) return;
    point.x = event.clientX;
    point.y = event.clientY;
    const dx = point.x - point.startX, dy = point.y - point.startY;
    if (Math.hypot(dx, dy) > 6) moved = true;
    if (!expanded() || !moved) return;
    const width = video.clientWidth, height = video.clientHeight;
    if (pinch) {
      const [a, b] = points.values();
      factor = Math.max(1, Math.min(5, pinch.factor * Math.hypot(a.x - b.x, a.y - b.y) / pinch.distance));
      // Keep the frame under the midpoint of the two fingers.
      x = (a.x + b.x - width)/2 - (pinch.x - width/2 - pinch.offsetX) * factor / pinch.factor;
      y = (a.y + b.y - height)/2 - (pinch.y - height/2 - pinch.offsetY) * factor / pinch.factor;
    } else if (!point.pinched && motion.drag(point, dx, dy)) {
      return;
    } else if (!point.pinched && factor > 1) {
      x = point.originX + dx;
      y = point.originY + dy;
    } else return;
    const fit = video.videoWidth ? Math.min(width / video.videoWidth, height / video.videoHeight) : 1;
    const maxX = Math.max(0, (video.videoWidth * fit * factor - width) / 2);
    const maxY = Math.max(0, (video.videoHeight * fit * factor - height) / 2);
    x = Math.max(-maxX, Math.min(maxX, x));
    y = Math.max(-maxY, Math.min(maxY, y));
    video.style.transform = 'translate(' + x + 'px,' + y + 'px) scale(' + factor + ')';
  });
  function finish(event) {
    const point = points.get(event.pointerId);
    if (!point) return;
    points.delete(event.pointerId);
    pinch = null;
    if (expanded() && !point.pinched && point.dismiss && motion.finish(point, event)) close();
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) video.addEventListener(type, finish);
}
document.querySelectorAll('video[data-video]').forEach(video => {
  const slide = video.parentElement;
  const controls = slide.querySelector('.video-controls');
  const playback = controls.querySelector('[data-playing]');
  const volume = controls.querySelector('[aria-pressed]');
  const progress = controls.querySelector('.video-progress');
  const status = slide.querySelector('.video-status');
  const statusText = status.querySelector('span');
  const retry = status.querySelector('button');
  const replay = slide.querySelector('.replay');
  const collapse = controls.querySelector('.collapse-video');
  bindVideoGestures(video, collapse);
  let userPaused = false, rebuffering = false;
  let retries = 0, attempt = 0, resumeAt = 0, retryReady = false;
  function showVideoStatus(loading, failed = false) {
    status.hidden = !loading && !failed;
    status.dataset.loading = String(loading);
    retry.hidden = !failed;
    statusText.textContent = failed ? 'Видео не загрузилось' : 'Загружаем видео…';
  }
  function updatePlayback() {
    replay.hidden = !video.ended;
    playback.dataset.playing = String(!video.ended && (!video.paused || slide.classList.contains('is-buffering')));
    playback.setAttribute('aria-label', playback.dataset.playing === 'true' ? 'Пауза' : 'Воспроизвести');
  }
  function updateProgress() {
    const duration = Number.isFinite(video.duration) ? video.duration : 0;
    progress.disabled = duration <= 0;
    progress.max = duration || 1;
    progress.value = video.currentTime;
    progress.style.setProperty('--played', (duration ? video.currentTime / duration * 100 : 0) + '%');
  }
  function playBuffered() {
    if (!visibleVideos.has(video) || document.hidden || (lightbox.open && video !== journalVideo) || userPaused || video.ended) {
      slide.classList.remove('is-buffering');
      video.pause();
      delete video.dataset.started;
      if (!video.error) showVideoStatus(false);
      updatePlayback();
      return;
    }
    if (retryReady) {
      retryReady = false;
      video.classList.remove('ready');
      const source = new URL(video.dataset.video);
      source.searchParams.set('retry', String(++attempt));
      video.src = source.href;
      return;
    }
    if (video.error) return;
    if (video.dataset.started) return;
    const time = video.currentTime;
    const required = Math.min(rebuffering ? 2 : .35, video.duration - time);
    const buffered = video.buffered;
    let ahead = 0;
    for (let i = 0; i < buffered.length; i++) {
      if (buffered.start(i) <= time + .05 && buffered.end(i) >= time) {
        ahead = buffered.end(i) - time;
        break;
      }
    }
    const ready = video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA &&
        Number.isFinite(required) && ahead + .05 >= required;
    slide.classList.toggle('is-buffering', !ready);
    showVideoStatus(!ready);
    updatePlayback();
    if (ready) {
      video.dataset.started = 'true';
      video.play().catch(() => { delete video.dataset.started; updatePlayback(); });
    }
  }
  videoControllers.set(video, playBuffered);
  function restart() {
    userPaused = rebuffering = false;
    delete video.dataset.started;
    replay.hidden = true;
    video.currentTime = 0;
    playBuffered();
  }
  replay.addEventListener('click', restart);
  video.addEventListener('ended', () => {
    delete video.dataset.started;
    slide.classList.remove('is-buffering');
    showVideoStatus(false);
    updatePlayback();
  });
  playback.addEventListener('click', () => {
    if (video.ended) return restart();
    userPaused = playback.dataset.playing === 'true';
    playBuffered();
  });
  function syncVolume() {
    volume.setAttribute('aria-pressed', String(video.muted));
    volume.setAttribute('aria-label', video.muted ? 'Включить звук' : 'Выключить звук');
  }
  syncVolume();
  volume.addEventListener('click', () => {
    video.muted = !video.muted;
    syncVolume();
  });
  progress.addEventListener('input', () => {
    video.currentTime = Number(progress.value);
    updateProgress();
  });
  for (const event of ['timeupdate', 'durationchange']) video.addEventListener(event, updateProgress);
  for (const event of ['play', 'pause', 'seeked']) video.addEventListener(event, updatePlayback);
  for (const event of ['loadeddata', 'progress', 'canplay', 'seeked']) video.addEventListener(event, playBuffered);
  video.addEventListener('waiting', () => {
    if (video.paused || video.ended) return;
    rebuffering = true;
    video.pause();
    delete video.dataset.started;
    playBuffered();
  });
  video.addEventListener('playing', () => {
    rebuffering = false;
    video.classList.add('ready');
  });
  video.addEventListener('emptied', () => video.classList.remove('ready'));
  video.addEventListener('loadedmetadata', () => {
    if (resumeAt > 0 && resumeAt < video.duration) video.currentTime = resumeAt;
    resumeAt = 0;
  });
  video.addEventListener('error', () => {
    if (!video.hasAttribute('src')) return;
    delete video.dataset.started;
    slide.classList.remove('is-buffering');
    video.classList.remove('ready');
    resumeAt = video.currentTime || resumeAt;
    if ([2, 4].includes(video.error?.code) && retries < 2) {
      showVideoStatus(true);
      setTimeout(() => {
        if (signal.aborted || !video.hasAttribute('src')) return;
        retryReady = true;
        playBuffered();
      }, 750 * ++retries);
    } else {
      showVideoStatus(false, true);
    }
    updatePlayback();
  });
  retry.addEventListener('click', () => {
    retries = 0;
    userPaused = false;
    retryReady = true;
    showVideoStatus(true);
    playBuffered();
  });
  if (video === journalVideo) {
    lightbox.addEventListener('close', () => {
      if (lightbox.open) return;
      userPaused = rebuffering = retryReady = false;
      retries = attempt = resumeAt = 0;
      replay.hidden = true;
      showVideoStatus(true);
    });
  } else {
    videoObserver.observe(slide);
  }
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') document.querySelector('.video.expanded .collapse-video')?.click();
}, {signal});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) visibleVideos.forEach(video => { delete video.dataset.started; });
  playVisible();
}, {signal});
lightbox.addEventListener('close', playVisible);
busy = () => swipeInProgress || lightbox.open || Boolean(document.querySelector('.video.expanded'));
disposePage = () => {
  lifetime.abort();
  viewerRequest?.abort();
  layoutObserver.disconnect();
  thumbnails.disconnect();
  videoObserver.disconnect();
  visibleVideos.clear();
  for (const video of videoControllers.keys()) {
    video.pause();
    video.removeAttribute('src');
    video.load();
  }
  for (const image of document.images) {
    if (image.src.startsWith('blob:')) URL.revokeObjectURL(image.src);
  }
};
const watch = document.querySelector('#watch');
async function watchState() {
  if (!watch) return;
  const journal = watch.dataset.journal === 'true';
  const checking = watch.dataset.checking === 'true';
  while (!signal.aborted) {
    await pause(journal ? 700 : checking ? 65 : watch.dataset.idle === "true" ? 850 : 130);
    try {
      if (pending || signal.aborted) continue;
      const state = await (await fetch(watch.dataset.url, {signal})).json();
      if (signal.aborted || pending || busy() || document.hidden) continue;
      const banner = document.querySelector('#status');
      if (banner && state.history) {
        banner.hidden = false;
        banner.textContent = state.history;
      }
      if (journal) {
        if (search.value || document.querySelector('.repeat:not([hidden]), #journal-tools:not([hidden]), ' +
            '[data-filter]:not([data-filter=all])[aria-pressed=true]')) continue;
        const progress = document.querySelector("#journal-progress");
        progress.hidden = !state.active;
        progress.querySelector("span").textContent = state.history || "Загружаем ответы…";
        if (state.active) continue;
      }
      if (state.revision !== Number(watch.dataset.revision) ||
          (!journal && (state.checking !== checking || state.active !== (watch.dataset.auto === 'true')))) {
        await navigate(location.href, null, true);
      }
      if (journal) break;
    } catch {}
  }
}
watchState();
}
mountPage();
"""

ICON_PATHS = {
    "pin": '<path d="M19.5 10c0 5.2-7.5 11.5-7.5 11.5S4.5 15.2 4.5 10a7.5 7.5 0 0 1 15 0Z"/><circle cx="12" cy="10" r="2.6"/>',
    "send": '<path d="m21 3-6.5 18-4-7.5L3 9.6 21 3Zm0 0L10.5 13.5"/>',
    "skip": '<path d="m3 5 9 7-9 7V5Zm10 0 9 7-9 7V5Z"/>',
    "search": '<circle cx="10.5" cy="10.5" r="7"/><path d="m16 16 5 5"/>',
    "tune": '<path d="M3 7h3m5 0h10M3 17h10m5 0h3"/><circle cx="8.5" cy="7" r="2.5"/><circle cx="15.5" cy="17" r="2.5"/>',
    "heart": '<path fill="currentColor" stroke="none" d="M12 21 3.9 13a5 5 0 0 1 7.1-7.1l1 1 1-1a5 5 0 0 1 7.1 7.1Z"/>',
    "down": '<path fill="currentColor" stroke="none" d="M15 3H7c-1 0-1.7.6-2 1.5l-2 6A2 2 0 0 0 5 13h5l-.8 4.5a2 2 0 0 0 3.4 1.8L17 13V5a2 2 0 0 0-2-2Zm4 0h3v10h-3z"/>',
    "auto-arrow": '<path d="M4 12h12m-5-5 5 5-5 5m9-10v10"/>',
    "cards": '<path d="m10 4 9 2a2 2 0 0 1 1.5 2.4l-1.8 8.1"/><rect x="4" y="7" width="12" height="13" rx="2" transform="rotate(-10 10 13.5)"/>',
    "people": '<circle cx="9" cy="7" r="3"/><path d="M2 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2ZM16 4a3 3 0 0 1 0 6m2 3a5 5 0 0 1 4 5v2"/>',
    "list": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M8 3v18m4-13h5m-5 4h5"/>',
    "trash": '<path d="M4 7h16M6 7l1 14h10l1-14M9 7V4h6v3m-5 4v6m4-6v6"/>',
    "refresh": '<path d="M20 10a8 8 0 1 0-1 7m1-13v6h-6"/>',
    "moon": '<path d="M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
    "close": '<path d="m6 6 12 12M18 6 6 18"/>',
    "download": '<path d="M12 3v12m-4-4 4 4 4-4M4 16v5h16v-5"/>',
    "sleep": '<path d="M8 3a9 9 0 1 0 13 13A9.5 9.5 0 0 1 8 3Zm6 1h5l-5 6h5"/>',
    "play": '<path d="M8 5v14l11-7Z"/>',
    "pause": '<path d="M9 5v14M15 5v14"/>',
    "volume": '<path d="M11 5 6 9H3v6h3l5 4ZM15 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12"/>',
    "volume-off": '<path d="M11 5 6 9H3v6h3l5 4Zm5 4 5 6m0-6-5 6"/>',
}


INSTAGRAM_MENTION = re.compile(
    r"(?<![\w@])(?i:(?:instagram|insta|inst|инстаграм|инста|ins)[^\S\n]*:|инста[^\S\n]+)"
    r"[^\S\n]*\*{0,2}[^\S\n]*(@?([A-Za-z0-9_](?:[A-Za-z0-9_.]{0,28}[A-Za-z0-9_])?))"
    r"(?![\w-]|\.+[\w-])"
)


def profile_description(description):
    parts = []
    end = 0
    for match in INSTAGRAM_MENTION.finditer(description):
        start, username_end = match.span(1)
        parts.append(ESC(description[end:start]))
        parts.append(f'<a href="https://www.instagram.com/{match[2]}/">{ESC(match[1])}</a>')
        end = username_end
    parts.append(ESC(description[end:]))
    return "".join(parts)


def glyph(name):
    return (f'<svg class="{name}" viewBox="0 0 24 24" aria-hidden="true" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{ICON_PATHS[name]}</svg>')


def reaction_glyph(value):
    return glyph("heart" if value == "❤" else "down") if value in {"❤", "👎"} else ESC(value)


def emoji(value):
    return value.strip().replace("\ufe0f", "")


def is_search_status(message):
    return bool(message and not message.out and not media_kind(message) and
                "".join(emoji(message.raw_text or "").split()) in {"✨🔍", "✨🔎", "🔍✨", "🔎✨"})


def media_kind(message):
    if isinstance(getattr(message, "media", None), MessageMediaWebPage):
        return ""
    if message.photo:
        return "photo"
    if getattr(message, "video", None):
        return "video"
    return ""


def preview_size(photo):
    sizes = [(max(size.w, size.h), size.type) for size in getattr(photo, "sizes", []) or []
             if getattr(size, "w", 0) and getattr(size, "h", 0)]
    if not sizes or max(sizes)[0] < 800:
        return None
    return next((kind for width, kind in sorted(sizes) if 300 <= width <= 640), None)


def profile_digest(captions, media_hashes):
    data = json.dumps(list(zip(captions, media_hashes)), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def comparable_caption(caption):
    caption = re.sub(
        r"(?im)^(\s*(?:дата рождения|birth date|birthday)\s*:\s*)"
        r"\d{1,4}[./-]\d{1,2}[./-]\d{1,4}(?=[ \t]*(?:\n|$))",
        r"\g<1>{birth_date}", caption.strip())
    heading, _, description = caption.partition("\n")
    profile = re.fullmatch(
        r"([^,]+),[ \t]*\d{1,3}(?:[ \t]*,[ \t]*(.*?))?(?:[ \t]+[–—-][ \t]+(.*))?[ \t]*",
        heading)
    if not profile:
        return (caption,), ""
    name, location, inline_description = profile.groups()
    location = " ".join(emoji(location or "").casefold().split())
    if re.fullmatch(r"📍\s*\d+(?:[.,]\d+)?\s*(?:км|м|km|m)", location):
        location = "📍"
    return (name.strip().casefold(), inline_description, description.strip()), location


def caption_parts(stored, current):
    lines = stored.split("\n")
    index = 0
    parts = []
    for caption in current:
        end = index + caption.count("\n") + 1
        parts.append("\n".join(lines[index:end]))
        index = end
    if index == len(lines):
        yield parts
    # Telegram albums commonly store the whole caption on one item.
    # The exported/journal text joins the items with newlines.
    if sum(bool(caption.strip()) for caption in current) != 1:
        return
    for index in range(len(current)):
        after = len(current) - index - 1
        if stored.startswith("\n" * index) and stored.endswith("\n" * after):
            fallback = [""] * len(current)
            fallback[index] = stored[index:len(stored) - after]
            if fallback != parts:
                yield fallback


class ProfilePhotoUnavailable(RuntimeError):
    pass


class Helper:
    def __init__(self, client, bot):
        self.client, self.bot = client, bot
        self.db = sqlite3.connect(ROOT / "journal.sqlite3")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS journal (
                message_id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL,
                caption TEXT NOT NULL, answer TEXT NOT NULL, status TEXT NOT NULL,
                at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS journal_fingerprint ON journal(fingerprint, status, message_id);
            DROP VIEW IF EXISTS journal_profiles;
            CREATE VIEW journal_profiles AS
                SELECT message_id, fingerprint, caption, answer, status, first_seen AS at
                FROM (
                    SELECT j.*,
                        MIN(at) OVER (PARTITION BY fingerprint) AS first_seen,
                        ROW_NUMBER() OVER (PARTITION BY fingerprint
                            ORDER BY (status = 'sent') DESC, message_id DESC) AS rank
                    FROM journal j
                ) WHERE rank = 1;
            CREATE TABLE IF NOT EXISTS auto_replies (message_id INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS deleted (message_id INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS preferences (fingerprint TEXT PRIMARY KEY, answer TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS thumbnails (message_id INTEGER PRIMARY KEY, image BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        self.db.commit()
        self.auto = False
        self.auto_feedback_until = 0
        self.auto_feedback = ""
        self.auto_check = None
        self.manual_profile = None
        self.caption_index = {}
        self.caption_version = -1
        self.auto_deadline = 0
        self.auto_send = None
        self.auto_revision = None
        self.auto_retry_at = None
        self.auto_retrying = False
        self.composing = False
        self.notice = ""
        self.media_cache = OrderedDict()
        self.video_blocks = OrderedDict()
        self.video_starts = {}
        self.profile_slots = asyncio.Semaphore(3)
        self.video_origin = ''
        self.jobs = {}
        self.media_slots = asyncio.Semaphore(3)
        self.viewer_slots = asyncio.Semaphore(1)
        self.sync_task = None
        saved = self.db.execute("SELECT value FROM settings WHERE key = 'history_limit'").fetchone()
        self.history_limit = int(saved[0]) if saved else 100
        self.journal_notice = ""
        self.recent = {}
        self.deleted_updates = set()
        self.history_ready = False
        self.history_task = None
        self.history_due = None
        self.history_wait = 0
        self.last_history = float("-inf")
        self.revision = 0
        self.last_change = time.monotonic()
        self.synced_revision = -1
        self.sync_version = 0
        self.journal_generation = -1
        self.waiting = 0
        self.deadline = 0

    def subscribe(self):
        self.client.add_event_handler(self.message_changed, events.NewMessage(chats=self.bot))
        self.client.add_event_handler(self.message_changed, events.MessageEdited(chats=self.bot))
        self.client.add_event_handler(self.messages_deleted, events.MessageDeleted())

    async def message_changed(self, event):
        self.remember(event.message)

    async def messages_deleted(self, event):
        if event.chat_id is not None and event.chat_id != self.bot.id:
            return
        changed = False
        for message_id in event.deleted_ids:
            if message_id in self.recent:
                self.recent.pop(message_id)
                self.deleted_updates.add(message_id)
                changed = True
        if changed:
            self.changed()

    def changed(self):
        self.revision += 1
        self.last_change = time.monotonic()

    def remember(self, message, *, replace=True):
        message_id = getattr(message, "id", None)
        if not message_id or message_id in self.deleted_updates:
            return
        if message_id in self.recent and not replace:
            return
        newest = not self.recent or message_id >= max(self.recent)
        self.recent[message_id] = message
        if newest and not message.out and media_kind(message) == "video":
            document = message.video
            if (document.id, 0) not in self.video_blocks and document.id not in self.video_starts:
                self.video_starts[document.id] = get_running_loop().create_task(self.warm_video(document))
        if newest and not message.out and media_kind(message) == "photo":
            cached = self.media_cache.get((message_id, "photo"))
            if not cached or not cached[0]:
                self.schedule_media(message_id, "photo", message)
        if len(self.recent) > max(100, self.history_limit):
            del self.recent[min(self.recent)]
        self.changed()

    def set_history_limit(self, limit):
        if not 1 <= limit <= MAX_HISTORY_LIMIT:
            raise ValueError(f"Введите число от 1 до {MAX_HISTORY_LIMIT}.")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES ('history_limit', ?)", (str(limit),))
        self.history_limit = limit

    def request_history(self):
        now = time.monotonic()
        due = max(self.last_history + 12, now)
        if self.history_due is None:
            self.history_due = due
        self.poll_history()

    def poll_history(self):
        now = time.monotonic()
        if self.history_due is None or now < self.history_due:
            return
        if self.history_task and not self.history_task.done():
            return
        self.history_due = None
        self.last_history = now
        self.history_task = get_running_loop().create_task(self.refresh_history())

    async def refresh_history(self):
        try:
            before = self.recent.copy()
            for message in await self.client.get_messages(self.bot, limit=self.history_limit, wait_time=1):
                if self.recent.get(message.id) is before.get(message.id):
                    self.remember(message)
            self.history_ready = True
            self.history_wait = 0
            self.changed()
        except FloodWaitError as exc:
            self.history_wait = time.monotonic() + max(1, exc.seconds) + 1
            self.history_due = self.history_wait
            self.changed()
        except Exception:
            self.history_due = time.monotonic() + 15
            self.history_wait = self.history_due
            self.changed()

    def album_pending(self):
        latest = self.latest()
        return bool(latest and not latest.out and latest.grouped_id and
                    time.monotonic() - self.last_change < 0.6)

    def current_revision(self):
        return self.revision * 2 + int(not self.album_pending())

    def latest(self):
        return self.recent[max(self.recent)] if self.recent else None

    def history_status(self):
        remaining = max(0, int(self.history_wait - time.monotonic() + 0.999))
        return f"Telegram попросил подождать. Повтор через {remaining} сек." if remaining else ""

    def read(self):
        recent = [self.recent[key] for key in sorted(self.recent, reverse=True)[:30]]
        if not recent:
            return None, [], [], []
        top = recent[0]
        if top.out or self.album_pending():
            return top, [], [], recent
        group = [top]
        if top.grouped_id:
            group = sorted((m for m in recent if m.grouped_id == top.grouped_id),
                           key=lambda m: m.id)
        buttons = []
        for message in [*reversed(group), *recent[len(group):]]:
            if message.out:
                continue
            if isinstance(message.reply_markup, ReplyKeyboardHide):
                break
            if message not in group:
                # Only carry forward Telegram's persistent reply keyboard.
                row_buttons = [b for row in message.buttons or [] for b in row]
                if row_buttons and any(isinstance(b.button.type, ButtonTypeDefault) for b in row_buttons):
                    buttons = row_buttons
                    break
                continue
            if message.buttons:
                buttons = [b for row in message.buttons for b in row]
                break
        return top, group, buttons, recent

    def journal_loading(self):
        return (not self.history_ready or self.history_due is not None or
                bool(self.history_task and not self.history_task.done()) or
                self.synced_revision != self.revision or bool(self.sync_task and not self.sync_task.done()))

    def request_sync(self):
        if self.synced_revision == self.revision or self.album_pending():
            return
        if self.sync_task and not self.sync_task.done():
            return
        self.synced_revision = self.revision
        self.sync_task = get_running_loop().create_task(self.sync_answers())

    async def sync_answers(self):
        try:
            recent = [self.recent[key] for key in sorted(self.recent, reverse=True)[:self.history_limit]]
            for index, answer in enumerate(recent[:-1]):
                if not answer.out or emoji(answer.raw_text) not in {"❤", "👎"}:
                    continue
                top = recent[index + 1]
                if top.out or not media_kind(top) or self.sent(top) or self.is_deleted(top.id) or self.was_auto_replied(top.id):
                    continue
                group = [top]
                if top.grouped_id:
                    for item in recent[index + 2:]:
                        if item.grouped_id != top.grouped_id:
                            break
                        group.append(item)
                    else:
                        continue
                    group.reverse()
                if not all(map(media_kind, group)):
                    continue
                try:
                    key = await self.profile_key(group)
                except Exception:
                    continue
                if self.is_deleted(top.id) or self.was_auto_replied(top.id):
                    continue
                with self.db:
                    self.db.execute(
                        "INSERT OR IGNORE INTO journal(message_id,fingerprint,caption,answer,status,at)"
                        " VALUES (?,?,?,?,?,?)",
                        (top.id, key, "\n".join(item.raw_text for item in group), answer.raw_text,
                         "sent", top.date.strftime("%Y-%m-%d %H:%M:%S")))
                self.sync_version += 1
        except Exception:
            self.notice = "Не удалось сверить ответы с Telegram."

    def was_auto_replied(self, message_id):
        return self.db.execute("SELECT 1 FROM auto_replies WHERE message_id = ?", (message_id,)).fetchone()

    def is_deleted(self, message_id):
        return self.db.execute("SELECT 1 FROM deleted WHERE message_id = ?", (message_id,)).fetchone()

    def matching_captions(self, caption):
        # Normalize the journal once per change, before fetching any photo bytes.
        if self.caption_version != self.db.total_changes:
            index = {}
            for key, text in self.db.execute("SELECT fingerprint, caption FROM journal_profiles WHERE status = 'sent'"):
                normalized, location = comparable_caption(text)
                index.setdefault(normalized, []).append((key, text, location))
            self.caption_index = index
            self.caption_version = self.db.total_changes
        normalized, location = comparable_caption(caption)
        for key, text, stored_location in self.caption_index.get(normalized, ()):
            if location == stored_location or (location and stored_location and "📍" in (location, stored_location)):
                yield key, text

    async def profile_fingerprints(self, group):
        captions = [item.raw_text or "" for item in group]
        media_hashes = []
        for item in group:
            if media_kind(item) == "video":
                payload = f"video:{item.video.id}".encode()
            else:
                payload, _ = await self.load_media(item.id, "photo", item)
                if not payload:
                    raise ProfilePhotoUnavailable("Telegram не вернул фото анкеты")
            media_hashes.append(hashlib.sha256(payload).hexdigest())
        key = profile_digest(captions, media_hashes)
        if self.choice(key) is not None:
            return key, []
        matches = []
        for stored_key, stored_caption in self.matching_captions("\n".join(captions)):
            if any(profile_digest(parts, media_hashes) == stored_key
                   for parts in caption_parts(stored_caption, captions)):
                matches.append(stored_key)
        return key, matches

    async def profile_key(self, group):
        key, matches = await self.profile_fingerprints(group)
        if self.choice(key) is None and len(matches) == 1:
            return matches[0]
        return key

    def schedule_media(self, message_id, mode, message=None):
        lookup = (message_id, mode)
        task = self.jobs.get(lookup)
        if task is None:
            task = get_running_loop().create_task(self.fetch_media(message_id, mode, message))
            self.jobs[lookup] = task
            task.add_done_callback(lambda _: self.jobs.pop(lookup, None))
        return task

    async def fetch_media(self, message_id, mode, message):
        lookup = (message_id, mode)
        slots = self.media_slots
        if mode == "original":
            slots = self.viewer_slots
        elif mode == "photo" and message and self.latest() and (
                self.latest().id == message_id or
                (message.grouped_id and message.grouped_id == self.latest().grouped_id)):
            slots = self.profile_slots
        async with slots:
            try:
                item = message or self.recent.get(message_id) or await self.client.get_messages(self.bot, ids=message_id)
                kind = media_kind(item) if item else ""
                if mode == "preview" and kind == "photo":
                    size = preview_size(item.photo)
                    result = (await item.download_media(bytes, thumb=size), "image/jpeg") if size else (None, "")
                elif mode == "thumb" and kind:
                    data = await item.download_media(bytes, thumb=0)
                    if data and not self.is_deleted(message_id):
                        with self.db:
                            self.db.execute("INSERT OR REPLACE INTO thumbnails VALUES (?, ?)",
                                            (message_id, data))
                    result = (data, "image/jpeg")
                elif mode == "original" and kind == "video":
                    result = (b"video", "application/x-leo-video")
                elif mode in {"photo", "original"} and kind == "photo":
                    result = (await item.download_media(bytes), "image/jpeg")
                else:
                    result = (None, "")
            except Exception:
                result = (None, "")
        self.media_cache[lookup] = result
        while (len(self.media_cache) > 24 or
               sum(len(data) for data, _ in self.media_cache.values() if data) > 68 * 1024 * 1024):
            self.media_cache.popitem(last=False)
        return result

    async def video_document(self, message_id):
        message = self.recent.get(message_id)
        if message is None:
            message = await self.client.get_messages(self.bot, ids=message_id)
        return message.video if message and not message.out else None

    async def warm_video(self, document):
        # Share the first range with the player if it opens during prefetch.
        try:
            async for _ in self.video_chunks(document, 0, VIDEO_BLOCK - 1):
                pass
        except Exception:
            pass  # The player will request the range normally.
        finally:
            self.video_starts.pop(document.id, None)

    async def video_chunks(self, document, offset, end):
        startup = self.video_starts.get(document.id)
        if offset == 0 and startup and startup is not asyncio.current_task():
            await asyncio.shield(startup)
        # Keep the Telegram iterator and its download connection open across the range.
        while offset <= end:
            cached = self.video_blocks.get((document.id, offset))
            if cached is None:
                break
            self.video_blocks.move_to_end((document.id, offset))
            yield cached
            offset += VIDEO_BLOCK
        if offset > end:
            return

        chunks = self.client.iter_download(
            document, offset=offset, limit=(end - offset) // VIDEO_BLOCK + 1,
            request_size=VIDEO_BLOCK, file_size=document.size)
        try:
            async for data in chunks:
                block = bytes(data)
                self.video_blocks[(document.id, offset)] = block
                if len(self.video_blocks) > 40:
                    self.video_blocks.popitem(last=False)
                yield block
                offset += VIDEO_BLOCK
        finally:
            await chunks.close()

    async def load_media(self, message_id, mode, message=None):
        lookup = (message_id, mode)
        cached = self.media_cache.get(lookup)
        if cached and cached[0]:
            self.media_cache.move_to_end(lookup)
            return cached
        # A stale repeat check may be cancelled while the viewer still needs this download.
        return await asyncio.shield(self.schedule_media(message_id, mode, message))

    def inspect(self, include_key=True):
        top, group, buttons, _ = self.read()
        visuals = [item for item in group if media_kind(item)]
        key = ""
        if visuals and len(visuals) == len(group):
            key = get_running_loop().run_until_complete(self.profile_key(group)) if include_key else True
        return top, group, buttons, visuals, key

    def actions(self, group, buttons, key):
        if len(group) == 1 and is_search_status(group[0]):
            return [], False
        safe = [(i, b) for i, b in enumerate(buttons)
                if isinstance(b.button.type, (ButtonTypeDefault, InlineButtonTypeCallback))]
        if key:
            return [(i, b) for i, b in safe if emoji(b.text) in {"❤", "👎"}], False
        if group and len(group) == 1 and (group[0].media is None or isinstance(group[0].media, MessageMediaWebPage)) and group[0].raw_text.strip():
            current = [b.text for row in group[0].buttons or [] for b in row]
            menu = len(re.findall(r"(?m)^\s*\d+[.)]\s+", group[0].raw_text)) >= 2
            numbered = lambda label: bool(re.fullmatch(r"\d+(?:\s*🚀)?", emoji(label)))
            skip = self.ad_button(group, buttons)
            actions = [(i, b) for i, b in safe if b is skip or b.text in current or (menu and numbered(b.text))]
            return actions, not menu and not any(numbered(b.text) for _, b in actions)
        return [], False

    def manual_actions(self, group, buttons, key):
        actions, ad = self.actions(group, buttons, key)
        controls = [(f"press:{index}", button.text) for index, button in actions]
        if key and any(item.raw_text.strip() for item in group):
            for action, label in (("manual:heart", "❤️"), ("manual:down", "👎")):
                if not any(emoji(text) == emoji(label) for _, text in controls):
                    controls.append((action, label))
            controls.sort(key=lambda item: emoji(item[1]) != "❤")
        return controls, ad

    def sent(self, top):
        return self.db.execute("SELECT status FROM journal WHERE message_id = ?",
                               (top.id,)).fetchone()

    def press(self, top, group, button, key):
        return get_running_loop().run_until_complete(self.send_reaction(top, group, button, key))

    async def send_reaction(self, top, group, button, key, *, automatic=False):
        await asyncio.sleep(0)
        if automatic and not self.auto:
            return False
        if self.waiting == top.id or (key and (self.sent(top) or self.was_auto_replied(top.id))):
            raise RuntimeError("Ответ для этого сообщения уже отправлялся")
        latest = self.latest()
        if not latest or latest is not top:
            if automatic:
                return False
            raise RuntimeError("Чат обновился. Проверьте новое сообщение")
        text = button if isinstance(button, str) else button.text
        if automatic:
            with self.db:
                self.db.execute("INSERT INTO auto_replies VALUES (?)", (top.id,))
        elif key:
            self.db.execute(
                "INSERT INTO journal(message_id,fingerprint,caption,answer,status,at) VALUES (?,?,?,?,?,?)",
                (top.id, key, "\n".join(m.raw_text for m in group), text, "pending",
                 top.date.strftime("%Y-%m-%d %H:%M:%S")))
            self.db.commit()
        self.waiting = top.id
        self.deadline = time.monotonic() + 25
        try:
            result = await (self.client.send_message(self.bot, text, parse_mode=None)
                            if isinstance(button, str) else button.click())
        except FloodWaitError:
            # Telegram rejected the send before accepting any message.
            self.waiting = 0
            if automatic:
                with self.db:
                    self.db.execute("DELETE FROM auto_replies WHERE message_id = ?", (top.id,))
            elif key:
                with self.db:
                    self.db.execute("DELETE FROM journal WHERE message_id = ? AND status = 'pending'", (top.id,))
            raise
        if getattr(result, "out", False):
            self.remember(result, replace=False)
        if key and not automatic:
            self.db.execute("UPDATE journal SET status = 'sent' WHERE message_id = ?", (top.id,))
            self.db.commit()
        return True

    def send_command(self, top, group, buttons, key, command):
        reactions, _ = self.manual_actions(group, buttons, key)
        if not top or not reactions or self.waiting == top.id:
            raise RuntimeError("Откройте активную анкету и попробуйте снова")
        matching = [b for b in buttons
                    if isinstance(b.button.type, (ButtonTypeDefault, InlineButtonTypeCallback))
                    and "".join(emoji(b.text).split()) == "".join(emoji(command).split())]
        if len(matching) > 1:
            raise RuntimeError("Бот показал несколько одинаковых кнопок")
        if matching:
            self.press(top, group, matching[0], "")
        else:
            latest = self.latest()
            if not latest or latest.id != top.id:
                raise RuntimeError("Чат обновился. Проверьте новую анкету")
            self.waiting = top.id
            self.deadline = time.monotonic() + 25
            self.remember(self.client.send_message(self.bot, command, parse_mode=None), replace=False)

    def send_composed_text(self, body):
        if not self.composing:
            raise RuntimeError("Сначала нажмите 💌 📹 🎤")
        if not body.strip() or len(body.encode("utf-16-le")) // 2 > 4096:
            raise RuntimeError("Введите от 1 до 4096 символов")
        self.remember(self.client.send_message(self.bot, body, parse_mode=None, link_preview=False), replace=False)
        self.composing = False
        self.deadline = time.monotonic() + 25
        self.notice = "Сообщение отправлено."

    def choice(self, key):
        result = self.db.execute(
            """SELECT COALESCE(p.answer, j.answer) FROM journal j
            LEFT JOIN preferences p ON p.fingerprint = j.fingerprint
            WHERE j.fingerprint = ? AND j.status = 'sent'
            ORDER BY j.message_id DESC LIMIT 1""", (key,)).fetchone()
        return result[0] if result else None

    def journal_page(self, category="all", query="", offset=0):
        # The profile view ranks duplicates. Reuse its result until SQLite changes.
        if self.journal_generation != self.db.total_changes:
            self.journal_groups = {"all": [], "liked": [], "disliked": []}
            for row in self.db.execute("""
                    SELECT j.message_id, j.caption, j.answer, j.status, j.at, COALESCE(p.answer, j.answer)
                    FROM journal_profiles j LEFT JOIN preferences p ON p.fingerprint = j.fingerprint
                    ORDER BY j.at DESC, j.message_id DESC
                    """):
                self.journal_groups["all"].append(row)
                if row[3] == "sent":
                    reaction = emoji(row[5])
                    if reaction in {"❤", "👎"}:
                        self.journal_groups["liked" if reaction == "❤" else "disliked"].append(row)
            self.journal_generation = self.db.total_changes
        source = self.journal_groups[category]
        if query:
            needle = query.casefold()
            source = [row for row in source if needle in row[1].casefold()]
        page = source[offset:offset + 24]
        return page, offset + len(page) < len(source)

    def edit_journal(self, row_id, action):
        row = self.db.execute("SELECT fingerprint FROM journal WHERE message_id = ?",
                              (row_id,)).fetchone()
        if not row:
            return
        key = row[0]
        with self.db:
            if action == "delete":
                self.db.execute("INSERT OR IGNORE INTO deleted SELECT message_id FROM journal WHERE fingerprint = ?", (key,))
                self.db.execute("DELETE FROM thumbnails WHERE message_id IN (SELECT message_id FROM journal WHERE fingerprint = ?)", (key,))
                self.db.execute("DELETE FROM journal WHERE fingerprint = ?", (key,))
                self.db.execute("""DELETE FROM preferences WHERE fingerprint = ?
                    AND NOT EXISTS (SELECT 1 FROM journal WHERE fingerprint = ?)""", (key, key))
            elif action in {"❤", "👎"}:
                self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?, ?)", (key, action))
        self.auto_revision = None

    def ad_button(self, group, buttons):
        if len(group) != 1:
            return None
        message = group[0]
        if message.media is not None and not isinstance(message.media, MessageMediaWebPage):
            return None
        caption = (message.raw_text or "").strip().casefold()
        if not caption or is_search_status(message):
            return None
        if re.search(r"(?m)^\s*\d+[.)]\s*(?:смотреть анкеты|моя анкета|я больше не хочу)", caption):
            return None
        if re.search(r"\b(?:подожд[её]м пока|анкеты закончились|больше нет анкет|больше анкет нет|нет новых анкет)\b", caption):
            return None
        marked = bool(re.search(r"\b(?:leomatchglobal|реклам(?:а|ы|ный|ное|ная))\b", caption))
        attached = any(message.buttons or [])
        safe = [button for button in buttons if isinstance(button.button.type, (ButtonTypeDefault, InlineButtonTypeCallback))]
        skip_labels = {"пропустить рекламу", "закрыть рекламу"}
        labels = skip_labels | {"смотреть анкеты", "продолжить просмотр анкет", "продолжить смотреть анкеты"}
        if marked:
            labels.update(("пропустить", "дальше", "продолжить"))
        choices = []
        for button in safe:
            label = " ".join(emoji(button.text).casefold().split()).strip("🚀▶➡➜⏩ ")
            if label in labels:
                choices.append((button, label))
        if len(choices) != 1:
            return None
        choice, label = choices[0]
        if not attached:
            # Only reuse a one-button reply keyboard for an explicitly marked promo.
            if not marked or len(buttons) != 1 or not isinstance(choice.button.type, ButtonTypeDefault):
                return None
        elif not marked and label not in skip_labels:
            last_out = max((item for item in self.recent.values() if item.out and item.id < message.id),
                           key=lambda item: item.id, default=None)
            if len(safe) != 1 or not last_out or emoji(last_out.raw_text or "") not in {"❤", "👎"}:
                return None
        return choice

    async def repeat_choice(self, group):
        caption = "\n".join(item.raw_text or "" for item in group)
        if not any(self.matching_captions(caption)):
            return "", []
        return await self.profile_fingerprints(group)

    def checking_repeat(self):
        if not self.auto or self.composing:
            return False
        top, group, _, _, profile = self.inspect(include_key=False)
        if not profile or self.manual_profile == top.id or self.sent(top):
            return False
        if not any(re.search(r"[^\W_]", item.raw_text or "") for item in group):
            return False
        return (not self.history_ready or self.auto_revision != (self.current_revision(), self.sync_version)
                or self.auto_check is not None or self.auto_retry_at is not None
                or bool(self.auto_send and not self.auto_send.done())
                or self.waiting == top.id or bool(self.was_auto_replied(top.id)))

    async def auto_reply(self, top, group, button, key):
        try:
            if await self.send_reaction(top, group, button, key, automatic=True):
                self.notice = "Повтор пропущен." if key else "Реклама пропущена."
                answer = button if isinstance(button, str) else button.text
                self.auto_feedback = {"❤": "like", "👎": "dislike"}.get(emoji(answer), "") if key else ""
                self.auto_feedback_until = time.monotonic() + 4
        except Exception as exc:
            self.notice = f"Не удалось отправить автоответ. {exc}"
            self.auto = False

    def tick(self):
        if not self.auto or self.composing or not self.history_ready or self.album_pending():
            return
        if self.auto_send and not self.auto_send.done():
            return
        top, group, buttons, _, profile = self.inspect(include_key=False)
        if not top or self.waiting == top.id or self.sent(top) or self.was_auto_replied(top.id):
            return
        if profile and self.manual_profile == top.id:
            return
        if not profile:
            button = self.ad_button(group, buttons)
            if button:
                self.auto_send = get_running_loop().create_task(self.auto_reply(top, group, button, ""))
            return
        if not any(re.search(r"[^\W_]", item.raw_text or "") for item in group):
            return
        revision = (self.current_revision(), self.sync_version)
        retry_due = self.auto_retry_at is not None and time.monotonic() >= self.auto_retry_at
        if self.auto_revision != revision or retry_due:
            if self.auto_check and not self.auto_check.done():
                self.auto_check.cancel()
            self.auto_retrying = self.auto_revision == revision and retry_due
            self.auto_deadline = time.monotonic() + 8
            self.auto_revision = revision
            self.auto_retry_at = None
            self.auto_check = get_running_loop().create_task(self.repeat_choice(group))
            return
        if not self.auto_check:
            return
        if not self.auto_check.done():
            if time.monotonic() >= self.auto_deadline:
                self.auto_check.cancel()
                self.auto_check = None
                self.notice = "Проверка заняла слишком много времени. Анкету можно оценить вручную."
            return
        check, self.auto_check = self.auto_check, None
        try:
            key, matches = check.result()
        except ProfilePhotoUnavailable:
            if not self.auto_retrying:
                self.auto_retry_at = time.monotonic() + 0.6
            else:
                self.notice = "Не удалось проверить повтор. Анкету можно оценить вручную."
            return
        except Exception:
            return
        desired = self.choice(key)
        if not desired:
            candidates = [(match, self.choice(match)) for match in matches]
            reactions = {emoji(choice) for _, choice in candidates if choice}
            if len(reactions) != 1:
                return
            key, desired = next((match, choice) for match, choice in candidates if choice)
        if emoji(desired) not in {"❤", "👎"}:
            return
        actions, _ = self.actions(group, buttons, key)
        choices = [button for _, button in actions if emoji(button.text) == emoji(desired)]
        if len(choices) == 1:
            self.auto_send = get_running_loop().create_task(self.auto_reply(top, group, choices[0], key))
        elif not buttons and all(item.reply_markup is None for item in group):
            # The bot sometimes sends a known card without a keyboard.
            label = "❤️" if emoji(desired) == "❤" else "👎"
            self.auto_send = get_running_loop().create_task(self.auto_reply(top, group, label, key))


class Page(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, body, kind="text/html; charset=utf-8", code=200, filename=None):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                         f"script-src 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' {app.video_origin}; "
                         "connect-src 'self'; form-action 'self'; base-uri 'none'")
        self.send_header("X-Frame-Options", "DENY")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else body.encode("utf-8"))

    @staticmethod
    def journal_row(row_id, caption, answer, status, date, choice):
        reaction = emoji(choice) if status == "sent" else ""
        love_active = str(bool(choice and emoji(choice) == "❤")).lower()
        down_active = str(bool(choice and emoji(choice) == "👎")).lower()
        heading = re.split(r"\s+[–—-]\s+", caption.strip().split("\n", 1)[0], maxsplit=1)[0]
        parsed = re.fullmatch(r"(.+?,\s*\d{1,3}),\s*(.+)", heading)
        name, city = parsed.groups() if parsed else (heading, "")
        local_date = f'<time datetime="{ESC(date.replace(" ", "T"))}Z">{ESC(date[5:16])}</time>'
        subtitle = f"{ESC(city)} · {local_date}" if city else local_date
        category = {"❤": "liked", "👎": "disliked"}.get(reaction, "")
        icon = {"liked": "heart", "disliked": "close"}.get(category, "refresh")
        label = {"liked": "Нравится", "disliked": "Не нравится"}.get(category, "Не подтверждено")
        return f"""<tr data-answer="{category}"><td>
<div class=person>
<button class=avatar type=button data-open aria-label="Открыть медиа анкеты">
<img data-media="{BASE}/media?id={row_id}&amp;kind=thumb" data-video="{app.video_origin}{BASE}/video?id={row_id}" alt=""></button>
<button type=button class=person-text aria-expanded=false aria-controls="entry-{row_id}">
<strong>{ESC(name or "Анкета")}</strong><small>{subtitle}</small></button>
<button type=button class=choice aria-label="{label}. Изменить реакцию" aria-expanded=false aria-controls="entry-{row_id}">{glyph(icon)}</button>
</div>
<form class=repeat hidden id="entry-{row_id}" method=post action="{BASE}/journal">
<input type=hidden name=id value="{row_id}">
<p>{profile_description(caption)}</p>
<small>{local_date} · Ответ {reaction_glyph(emoji(answer))} {"" if status == "sent" else " · Не подтверждён"}</small>
<div class=segments>При повторе
<button name=action value="❤" aria-label="Ставить сердечко при повторе" aria-pressed="{love_active}">{glyph("heart")}</button>
<button name=action value="👎" aria-label="Ставить палец вниз при повторе" aria-pressed="{down_active}">{glyph("close")}</button>
<button class=delete name=action value=delete aria-label="Удалить запись" title="Удалить запись"
 onclick="return confirm('Удалить запись?')">{glyph("trash")}</button></div></form></td></tr>"""

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == BASE + "/journal/rows":
            params = parse_qs(url.query)
            category = params.get("filter", ["all"])[0]
            offset = params.get("offset", ["0"])[0]
            if category not in {"all", "liked", "disliked"} or not re.fullmatch(r"[0-9]{1,9}", offset):
                return self.send("", code=400)
            entries, more = app.journal_page(category, params.get("q", [""])[0].strip(), int(offset))
            rows = "".join(self.journal_row(*entry) for entry in entries)
            return self.send(json.dumps({"html": rows, "more": more}, ensure_ascii=False), "application/json")
        if url.path == BASE + "/journal":
            try:
                app.request_sync()
            except Exception:
                pass
            entries, more = app.journal_page()
            total, liked, disliked = (len(app.journal_groups[key]) for key in ("all", "liked", "disliked"))
            rows = [self.journal_row(*entry) for entry in entries]
            table = "".join(rows) or '<tr><td>Журнал пока пуст.</td></tr>'
            self.send(self.page("Журнал", f"""
<span hidden id=watch data-url="{BASE}/state?journal=1" data-journal="true" data-revision="{app.sync_version}"></span>
<div id=journal-tools class=journal-tools {"" if app.journal_notice else "hidden"}>
<div class=journal-sync>
<form method=post action="{BASE}/journal">
<label for=history-limit>Последние сообщения</label>
<input id=history-limit name=history_limit type=number min=1 max="{MAX_HISTORY_LIMIT}" step=1 required value="{app.history_limit}">
<button class=icon name=action value=refresh title="Обновить журнал" aria-label="Обновить журнал">{glyph("refresh")}</button></form>
<a class=icon href="{BASE}/updates">Проверить обновления</a>
<p role=alert {"" if app.journal_notice else "hidden"}>{ESC(app.journal_notice)}</p>
</div></div>
<label class=search-box>{glyph("search")}<input type=search id=journal-search aria-label="Поиск в журнале" placeholder="Поиск по анкетам"></label>
<div class=journal-counts role=group aria-label="Фильтры журнала">
<button type=button data-filter=all aria-pressed=true>Все {total}</button>
<button type=button data-filter=liked aria-label="Лайки {liked}" aria-pressed=false>{glyph("heart")} {liked}</button>
<button type=button data-filter=disliked aria-label="Дизлайки {disliked}" aria-pressed=false>{glyph("close")} {disliked}</button></div>
<div role=status class=journal-progress id=journal-progress{"" if app.journal_loading() else " hidden"}>{glyph("refresh")}
<span>{ESC(app.history_status() or "Загружаем ответы…")}</span></div>
<p id=no-results hidden>Анкеты не найдены.</p>
<div class=table-wrap><table aria-label="История ответов"><tbody>{table}</tbody></table></div>
<button type=button id=journal-more data-url="{BASE}/journal/rows" {"" if more else "hidden"}>Показать ещё</button>""", journal=True))
            return
        if url.path == BASE + "/csv":
            try:
                app.request_sync()
            except Exception as exc:
                return self.send(f"<meta charset=utf-8><p>{ESC(str(exc))}</p>", code=503)
            stream = io.StringIO()
            writer = csv.writer(stream)
            writer.writerow(["UTC", "Telegram ID", "Анкета", "Ответ", "Статус", "SHA-256"])
            for row in app.db.execute(
                    "SELECT at,message_id,caption,answer,status,fingerprint FROM journal_profiles ORDER BY at, message_id"):
                writer.writerow(["'" + v if isinstance(v, str) and
                                 v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row])
            return self.send(stream.getvalue().encode("utf-8-sig"), "text/csv", filename="leo-journal.csv")
        if url.path == BASE + "/state":
            params = parse_qs(url.query)
            if "journal" in params:
                revision = app.sync_version
                status = app.journal_loading()
            else:
                revision = app.current_revision()
                status = app.auto
            checking = "journal" not in params and app.checking_repeat()
            return self.send(json.dumps({"revision": revision, "active": status, "checking": checking,
                                         "history": app.history_status()}), "application/json")
        if url.path == BASE + "/media":
            try:
                params = parse_qs(url.query)
                message_id = int(params["id"][0])
                mode = params["kind"][0]
            except (KeyError, ValueError):
                return self.send("", code=400)
            if mode not in {"photo", "thumb", "original", "preview"} or message_id <= 0:
                return self.send("", code=400)
            if mode == "preview" and (message_id, "photo") in app.media_cache:
                original, _ = app.media_cache[(message_id, "photo")]
                if original:
                    return self.send("", code=204)
            if mode == "thumb":
                if app.is_deleted(message_id):
                    return self.send("", code=404)
                stored = app.db.execute("SELECT image FROM thumbnails WHERE message_id = ?",
                                        (message_id,)).fetchone()
                if stored:
                    return self.send(stored[0], "image/jpeg")
            cache_key = (message_id, mode)
            if mode == "original" and (message_id, "photo") in app.media_cache:
                photo = app.media_cache[(message_id, "photo")]
                if photo[0]:
                    cache_key = (message_id, "photo")
            cached = app.media_cache.get(cache_key)
            if cached is not None:
                app.media_cache.move_to_end(cache_key)
                data, kind = cached
                return self.send(data, kind) if data else self.send("", code=404)
            app.schedule_media(message_id, mode)
            return self.send("", code=202)
        if url.path != BASE:
            return self.send("Страница недоступна", code=404)
        try:
            app.request_sync()
            top, group, buttons, photos, key = app.inspect(include_key=False)
            actions, _ = app.manual_actions(group, buttons, key)
            caption = "\n".join(m.raw_text for m in group)
            searching = is_search_status(top)
            checking = app.checking_repeat()
            if checking:
                content = '<p role=status>Проверяем анкету по журналу…</p>'
            elif searching:
                content = '<p role=status>Бот ищет анкету…</p>'
            elif key:
                if app.auto:
                    # Once offered for manual input this card cannot be reclaimed by a late journal sync.
                    app.manual_profile = top.id
                content = self.gallery(photos, caption)
            else:
                content = self.gallery(photos)
                content += self.profile_caption(caption) if caption else "<p>Ожидание сообщения от бота.</p>"
            footer = ""
            ratings = {}
            if not checking and top and top.id != app.waiting and not app.sent(top) and not app.composing:
                controls = {}
                for action, label in actions:
                    reaction = emoji(label)
                    direction = {"❤": "right", "👎": "left"}.get(reaction)
                    if key and direction:
                        name, icon = ("Нравится", "heart") if direction == "right" else ("Не нравится", "close")
                        ratings[direction] = (f'<button name=action value="{action}" data-swipe="{direction}" '
                                              f'aria-label="{name}" title="{name}">{glyph(icon)}</button>')
                        continue
                    controls[int(action[6:])] = f'<button form=profile-form name=action value="{action}">{ESC(label)}</button>'
                if controls:
                    layout = self.keyboard_rows(group, buttons, controls)
                    footer += layout
            if app.composing:
                content += """<div class=composer><label for=body>Сообщение для анкеты</label>
<textarea id=body name=body maxlength=4096 rows=4 placeholder="Введите текст"></textarea>
</div>"""
                footer += """<div class=actions><button name=action value=cancel_message form=profile-form>Закрыть</button>
<button class=send name=action value=send_message form=profile-form>Отправить текст</button></div>"""
            elif ratings:
                content += f"""<div class=ratings role=group aria-label="Действия с анкетой">
{ratings.get("left", "")}
<button name=action value=compose aria-label="Написать сообщение" title="Написать сообщение">{glyph("send")}</button>
<button name=action value=sleep aria-label="Остановить просмотр анкет" title="Остановить просмотр анкет">{glyph("sleep")}</button>
{ratings.get("right", "")}
</div>"""
            elif not app.composing and not checking:
                footer += f'<button class=refresh-profile form=profile-form name=action value=refresh>{glyph("refresh")} Обновить</button>'
            waiting = not app.composing and (searching or app.auto or not app.history_ready or app.album_pending() or app.history_due is not None or
                bool(app.history_task and not app.history_task.done()) or
                bool(top and (top.out or app.waiting == top.id) and time.monotonic() < app.deadline))
            checked = str(app.auto).lower()
            banner = app.history_status() or ("" if searching else app.notice)
            if key and not banner and top and app.sent(top):
                banner = "Ответ на это сообщение уже записан. Обновите экран, чтобы проверить следующую анкету."
            if not banner and not app.history_ready:
                banner = "Загружаем анкеты…"
            persistent = " data-persistent" if app.history_status() or banner.startswith("Не удалось") else ""
            notice = f'<p class=notice role=status id=status{persistent}{" hidden" if not banner else ""}>{ESC(banner)}</p>'
            watch = f'<span hidden id=watch data-url="{BASE}/state" data-revision="{app.current_revision()}" data-auto="{checked}" data-checking="{str(checking).lower()}" data-idle="{str(not waiting).lower()}"></span>' if not app.composing else ""
            feedback = reaction = ""
            if time.monotonic() < app.auto_feedback_until:
                reaction, app.auto_feedback = app.auto_feedback, ""
                if key:
                    app.auto_feedback_until = 0
                    feedback = f'<div class=auto-pop aria-hidden=true>{glyph("auto-arrow")}</div>'
            self.send(self.page("Анкеты", f"""
{feedback}
<form id=profile-form method=post action="{BASE}">
<input type=hidden name=id value="{top.id if top else 0}">
<input type=hidden name=revision value="{app.current_revision()}">
{notice}<section class=profile {"data-swipe-card" if ratings else ""}>{content}
</section></form>{watch}""",
                controls=footer, auto_feedback=reaction))
        except Exception as exc:
            self.send(f'<meta charset=utf-8><p>{ESC(str(exc))}</p><a href="{BASE}">Попробовать снова</a>', code=503)

    @staticmethod
    def keyboard_rows(group, buttons, controls):
        for message in group:
            rows = message.buttons or []
            if [b for row in rows for b in row] == buttons:
                index = 0
                parts = []
                for row in rows:
                    selected = [controls[i] for i in range(index, index + len(row)) if i in controls]
                    index += len(row)
                    if selected:
                        parts.append('<div class=bot-row>' + "".join(selected) + '</div>')
                return "".join(parts)
        return '<div class=bot-row>' + "".join(controls.values()) + '</div>'

    def page(self, title, content, *, journal=False, controls="", auto_feedback=""):
        path = BASE + "/journal" if journal else BASE
        theme = app.db.execute("SELECT value FROM settings WHERE key = 'theme'").fetchone()
        dark = not theme or theme[0] == "dark"
        next_theme = "light" if dark else "dark"
        theme_label = "Светлая тема" if dark else "Тёмная тема"
        profile_active = ' aria-current="page" data-refresh' if not journal else ""
        journal_active = ' aria-current="page"' if journal else ""
        header = ""
        if journal:
            header = f"""<header><h1>{title}</h1>
<button type=button class=icon id=journal-options aria-controls=journal-tools aria-expanded="{str(bool(app.journal_notice)).lower()}"
 aria-label="Настройки журнала" title="Настройки журнала">{glyph("tune")}</button>
<a class=icon href="{BASE}/csv" aria-label="Скачать CSV" title="Скачать CSV">{glyph("download")}</a></header>"""
        auto_action = "stop" if app.auto else "start"
        checked = str(app.auto).lower()
        feedback = f' data-auto-feedback="{auto_feedback}"' if auto_feedback else ""
        return f"""<!doctype html><html lang=ru data-theme="{'dark' if dark else 'light'}">
<meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{title} — Помощник Дайвинчика</title>
<style>{APP_CSS}</style>
<div class=like-pop hidden aria-hidden=true>{glyph("heart")}</div>
<main class="{"journal" if journal else "profiles"}">{header}
{content}</main>
<footer id=dock{feedback}>{controls}
<nav aria-label="Разделы">
<a class=icon href="{BASE}" aria-label="Анкеты" title="Анкеты"{profile_active}>{glyph("cards")}</a>
<a class=icon href="{BASE}/journal" aria-label="Журнал" title="Журнал"{journal_active}>{glyph("list")}</a>
<form method=post action="{path}"><button class="icon auto" name=action value="{auto_action}" role=switch
 aria-label="Автопропуск" title="Автопропуск" aria-checked="{checked}" {"disabled" if app.composing else ""}>{glyph("skip")}</button></form>
<form method=post action="{path}"><button class=icon name=action value="theme:{next_theme}"
 aria-label="{theme_label}" title="{theme_label}">{glyph("sun" if dark else "moon")}</button></form>
</nav></footer>
<dialog id=lightbox aria-label="Просмотр медиа"><div class=zoom-area><img alt="Фото анкеты" draggable=false></div>
{self.video_player("", "Видео анкеты") if journal else ""}
<output class="photo-counter viewer-status" role=status></output><output class=photo-counter></output>
<button type=button class=close-viewer aria-label="Закрыть просмотр">{glyph("close")}</button></dialog>
<script>{GALLERY_JS}</script></html>"""

    @staticmethod
    def profile_caption(caption):
        heading, _, detail = caption.strip().partition("\n")
        if " – " in heading:
            heading, intro = heading.split(" – ", 1)
            detail = "\n".join(filter(None, (intro, detail)))
        return f'<h2 class=caption>{ESC(heading)}</h2>' + (f'<p class=caption>{profile_description(detail)}</p>' if detail else "")

    @staticmethod
    def profile_overlay(caption):
        identity, _, description = caption.strip().partition("\n")
        parts = re.split(r"\s+[–—-]\s+", identity, maxsplit=1)
        identity = parts[0].strip()
        if len(parts) > 1:
            description = "\n".join(filter(None, (parts[1], description)))
        parsed = re.fullmatch(r"(.+?),\s*(\d{1,3})(?:\s*,\s*(.+))?", identity)
        title, city = ESC(identity), ""
        if parsed:
            name, age, city = parsed.groups()
            title = f'{ESC(name)} <span class=age>{age}</span>'
        heading = f'<div class=profile-identity><h2>{title}</h2>'
        if city:
            heading += f'<span class=city>{glyph("pin")}{ESC(city)}</span>'
        heading += "</div>"
        bio = f'<div class=profile-bio tabindex=0>{profile_description(description)}</div>' if description else ""
        return f'<div class=profile-overlay>{heading}{bio}</div>'

    @staticmethod
    def preview(item, media):
        variants = getattr(media, "sizes", None) or getattr(media, "thumbs", None) or []
        for size in variants:
            if isinstance(size, PhotoStrippedSize):
                try:
                    image = base64.b64encode(utils.stripped_photo_to_jpg(size.bytes)).decode("ascii")
                    return f'<img class=preview src="data:image/jpeg;base64,{image}" alt="" aria-hidden=true>'
                except (ValueError, IndexError):
                    break
        source = f"{BASE}/media?id={item.id}&amp;kind=thumb"
        return f'<img class=preview data-media="{source}" alt="" aria-hidden=true>'

    @staticmethod
    def video_player(source, label):
        # The journal supplies the selected entry's URL when its viewer opens.
        options = "" if source else "hidden"
        playback = "muted" if source else ""
        return (f'<div class="slide video" {options}>'
                f'<video data-video="{source}" aria-label="{label}" {playback} playsinline preload=auto></video>'
                '<div class=video-controls role=group aria-label="Управление видео">'
                f'<button type=button data-playing=false aria-label="Воспроизвести">{glyph("play")}{glyph("pause")}</button>'
                '<input class=video-progress type=range min=0 max=1 step=any value=0 aria-label="Позиция видео" disabled>'
                f'<button type=button aria-pressed=true aria-label="Включить звук">{glyph("volume")}{glyph("volume-off")}</button>'
                f'<button type=button class=collapse-video aria-label="Свернуть видео">{glyph("close")}</button>'
                '</div>'
                f'<button type=button class=replay hidden aria-label="Смотреть снова">{glyph("refresh")}</button>'
                '<div class=video-status data-loading=true><span role=status>Загружаем видео…</span>'
                '<button type=button hidden>Повторить</button></div></div>')

    @staticmethod
    def gallery(visuals, caption=""):
        if not visuals:
            return ""
        items, dots = [], []
        count = len(visuals)
        for index, item in enumerate(visuals):
            kind = media_kind(item)
            label = f'{"Фото" if kind == "photo" else "Видео"} {index + 1} из {count}'
            source = f"{BASE}/media?id={item.id}&amp;kind={kind}"
            if kind == "photo":
                preview = Page.preview(item, item.photo)
                if preview_size(item.photo):
                    preview += (f'<img class=intermediate data-media="{BASE}/media?id={item.id}&amp;kind=preview" '
                                'alt="" aria-hidden=true>')
                items.append(f'<button type=button class=slide data-open aria-label="Открыть {label.lower()}">'
                             f'{preview}<img class=original data-media="{source}" alt="{label}" draggable=false></button>')
            else:
                source = f"{app.video_origin}{BASE}/video?id={item.id}"
                items.append(Page.video_player(source, label))
            state = "true" if index == 0 else "false"
            video_icon = glyph("play") if kind == "video" else ""
            dots.append(f'<button type=button aria-label="{label}" aria-current="{state}">{video_icon}</button>')
        controls = f'<div class=dots aria-label="Выбор медиа">{"".join(dots)}</div>' if count > 1 else ""
        overlay = Page.profile_overlay(caption) if caption else ""
        return f'<div class=gallery><div class=slides>{"".join(items)}</div>{overlay}{controls}</div>'

    def do_POST(self):
        if self.path not in {BASE, BASE + "/journal"}:
            return self.send("Страница недоступна", code=404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 65536:
                return self.send("Некорректный запрос", code=400)
            form = parse_qs(self.rfile.read(length).decode())
            action = form["action"][0]
            if action in {"theme:dark", "theme:light"}:
                with app.db:
                    app.db.execute("INSERT OR REPLACE INTO settings VALUES ('theme', ?)",
                                   (action.split(":")[1],))
            elif action == "refresh":
                if self.path.endswith("/journal"):
                    app.journal_notice = ""
                    try:
                        app.set_history_limit(int(form.get("history_limit", [""])[0]))
                    except ValueError:
                        app.journal_notice = f"Введите число от 1 до {MAX_HISTORY_LIMIT}."
                if not self.path.endswith("/journal") or not app.journal_notice:
                    app.request_history()
            elif action == "start":
                if app.composing:
                    raise RuntimeError("Завершите ввод сообщения")
                app.auto = True
                app.manual_profile = None
                app.auto_revision = None
                app.notice = "Автопропуск повторов включён."
            elif action == "stop":
                app.auto = False
                app.notice = "Автопропуск выключен."
            elif self.path.endswith("/journal"):
                app.edit_journal(int(form["id"][0]), action)
            elif action == "send_message":
                app.send_composed_text(form.get("body", [""])[0])
            elif action == "cancel_message":
                app.composing = False
                app.notice = "Поле сообщения закрыто."
            elif action == "sleep":
                app.auto = False
                top, group, buttons, _, key = app.inspect(include_key=False)
                app.send_command(top, group, buttons, key, SLEEP_COMMAND)
                app.notice = "Команда 💤 отправлена."
            else:
                top, group, buttons, _, key = app.inspect(include_key=False)
                if (app.checking_repeat() or (top.id if top else 0) != int(form["id"][0]) or
                        app.current_revision() != int(form["revision"][0])):
                    raise RuntimeError("Чат обновился. Проверьте новое сообщение")
                if action == "compose":
                    if app.composing:
                        raise RuntimeError("Завершите ввод сообщения")
                    app.send_command(top, group, buttons, key, MESSAGE_COMMAND)
                    app.composing = True
                    app.notice = "Команда отправлена. Введите текст."
                elif not app.composing:
                    command, index = action.split(":")
                    if command == "manual":
                        controls, _ = app.manual_actions(group, buttons, key)
                        button = dict(controls)[action]
                        command = "press"
                    else:
                        actions, _ = app.actions(group, buttons, key)
                        button = dict(actions)[int(index)]
                    if command == "press":
                        key = get_running_loop().run_until_complete(app.profile_key(group)) if key else ""
                        app.press(top, group, button, key)
                        app.notice = "Ответ отправлен."
        except Exception as exc:
            app.notice = f"Не удалось выполнить действие. {exc}"
        self.send_response(303)
        self.send_header("Location", self.path)
        self.end_headers()


class VideoPage(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, _, *, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != BASE + "/video":
            return self.send("", code=404)
        try:
            message_id = int(parse_qs(url.query)["id"][0])
        except (KeyError, ValueError):
            return self.send("", code=400)
        if message_id <= 0:
            return self.send("", code=400)
        self.serve_video(message_id)

    def telegram_result(self, coroutine):
        pending = asyncio.run_coroutine_threadsafe(coroutine, self.server.telegram_loop)
        try:
            return pending.result(timeout=25)
        finally:
            if not pending.done():
                pending.cancel()

    def serve_video(self, message_id):
        try:
            document = self.telegram_result(self.server.helper.video_document(message_id))
        except Exception:
            return self.send("", code=503)
        if not document or not document.size or not document.mime_type.startswith("video/"):
            return self.send("", code=404)

        total = document.size
        range_header = self.headers.get("Range")
        start, end = 0, total - 1
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
            if match:
                first, last = match.groups()
                if first:
                    start = int(first)
                    if last:
                        end = min(int(last), end)
                elif last:
                    start = max(0, total - int(last))
                else:
                    start = total
            if not match or start > end or start >= total:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{total}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if first:
                end = min(end, start + 16 * VIDEO_BLOCK - 1)

        offset = start // VIDEO_BLOCK * VIDEO_BLOCK
        chunks = self.server.helper.video_chunks(document, offset, end)
        next_block = None
        try:
            next_block = asyncio.run_coroutine_threadsafe(anext(chunks, b""), self.server.telegram_loop)
            self.send_response(206 if range_header else 200)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Type", document.mime_type)
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Cache-Control", "no-store")
            if range_header:
                self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
            self.end_headers()
            while next_block is not None:
                block = next_block.result(timeout=25)
                next_block = None
                begin = max(0, start - offset)
                finish = min(len(block), end - offset + 1)
                if finish <= begin:
                    self.close_connection = True
                    break
                if offset + VIDEO_BLOCK <= end:
                    next_block = asyncio.run_coroutine_threadsafe(
                        anext(chunks, b""), self.server.telegram_loop)
                self.wfile.write(block[begin:finish])
                offset += VIDEO_BLOCK
        except Exception:
            self.close_connection = True
        finally:
            if next_block is not None:
                next_block.cancel()
            # Closing the iterator releases the Telegram download connection.
            async def close_chunks():
                await asyncio.sleep(0)
                await chunks.aclose()
            try:
                self.telegram_result(close_chunks())
            except Exception:
                pass


@contextmanager
def video_http(helper):
    with ThreadingHTTPServer(("127.0.0.1", 0), VideoPage) as server:
        server.telegram_loop = get_running_loop()
        server.helper = helper
        helper.video_origin = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=lambda: server.serve_forever(poll_interval=0.1), daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def session(client, prompt, secret_prompt):
    try:
        if secret_prompt:
            client.start(phone=lambda: prompt("Номер телефона с кодом страны"),
                         code_callback=lambda: prompt("Код входа из Telegram"),
                         password=lambda: secret_prompt("Пароль двухэтапной проверки"))
        else:
            client.start()
        yield
    finally:
        client.disconnect()


def main(prompt=input, secret_prompt=None, on_ready=None, data_dir=None, should_stop=None,
         on_auto_stopped=None, on_auto_mode_changed=None, consume_auto_stop=None):
    global app, ROOT
    if data_dir is not None:
        ROOT = Path(data_dir) / "leo-helper"
    else:
        os.umask(0o077)
    ROOT.mkdir(mode=0o700, exist_ok=True)
    config = ROOT / "api.json"
    if config.exists():
        api_id, api_hash = json.loads(config.read_text())
    else:
        api_id = int(prompt("Telegram api_id: "))
        api_hash = prompt("Telegram api_hash: ").strip()
    client = TelegramClient(str(ROOT / "account"), api_id, api_hash,
                            request_retries=0, flood_sleep_threshold=0)
    with session(client, prompt, secret_prompt):
        bot = client.get_entity(BOT)
        if not bot.bot:
            raise RuntimeError("Telegram не подтвердил получателя как бота")
        config.write_text(json.dumps([api_id, api_hash]))
        app = Helper(client, bot)
        app.subscribe()
        app.request_history()
        with video_http(app), HTTPServer(("127.0.0.1", 0 if on_ready else 8765), Page) as server:
            # Let Telethon process network traffic while waiting for the next UI poll.
            server.timeout = 0
            next_auto = 0
            reported_auto = False
            url = f"http://127.0.0.1:{server.server_port}{BASE}"
            if on_ready:
                on_ready(url)
            else:
                print(f"Откройте на этом телефоне {url}", flush=True)
            while should_stop is None or not should_stop():
                if consume_auto_stop and consume_auto_stop():
                    app.auto = False
                    app.notice = "Автопропуск выключен."
                server.handle_request()
                if app.auto != reported_auto:
                    if reported_auto and not app.auto and on_auto_stopped and app.notice.startswith("Не удалось отправить"):
                        on_auto_stopped("Откройте приложение, чтобы продолжить просмотр.")
                    reported_auto = app.auto
                    if on_auto_mode_changed:
                        on_auto_mode_changed(reported_auto)
                app.poll_history()
                app.request_sync()
                now = time.monotonic()
                if app.auto and now >= next_auto:
                    was_auto = app.auto
                    next_auto = now + 0.06
                    try:
                        app.tick()
                    except Exception as exc:
                        app.auto = False
                        app.notice = f"Остановлено. Проверьте чат. {exc}"
                    if was_auto and not app.auto and on_auto_stopped:
                        on_auto_stopped("Откройте приложение, чтобы продолжить просмотр.")
                get_running_loop().run_until_complete(asyncio.sleep(0.015))


if __name__ == "__main__":
    main()
