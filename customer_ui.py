"""Lightweight same-origin customer workspace; opt-in private pilot only."""
import os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response

def enabled():
    if os.getenv("SITEGUARD_CUSTOMER_API") != "1" or os.getenv("SITEGUARD_CUSTOMER_UI") != "1" or os.getenv("SITEGUARD_PRIVATE_PILOT") != "1":
        raise HTTPException(404, headers={"Cache-Control": "no-store"})

router = APIRouter(dependencies=[Depends(enabled)])
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>SiteGuard | Customer workspace</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#edf4ff;font:16px/1.6 system-ui,sans-serif}main{max-width:800px;margin:auto;padding:24px}h1{font-size:clamp(30px,6vw,44px);line-height:1.15}h2{font-size:22px}p,small{color:#afc0d5}.brand{color:#80e6bf;font-weight:800;letter-spacing:.08em}.panel,article{background:#142238;border:1px solid #293d55;border-radius:16px;padding:20px;margin:16px 0}form{display:grid;gap:10px}input,button{font:inherit;border-radius:8px;padding:12px}input{background:#0b1220;color:#edf4ff;border:1px solid #60758d;min-width:0;width:100%}button{background:#80e6bf;color:#09271e;border:0;font-weight:700;cursor:pointer}button.secondary{background:transparent;color:#edf4ff;border:1px solid #60758d}button:disabled{opacity:.5;cursor:not-allowed}button:focus-visible,input:focus-visible{outline:3px solid #80e6bf;outline-offset:3px}.toolbar{display:flex;flex-wrap:wrap;gap:10px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px}.metric{background:#0e192b;padding:12px;border-radius:8px}.metric strong{display:block;font-size:24px}.good{color:#80e6bf}.bad{color:#fda4af}article{overflow-wrap:anywhere}[hidden]{display:none!important}#message{min-height:1.6em}#login{max-width:440px}
</style><script defer src="/customer.js"></script></head><body><main>
<div class="brand">◇ SITEGUARDHQ</div><h1>Customer workspace</h1><p>Private pilot · Website availability, response times and SSL certificates</p>
<p id="message" role="status" aria-live="polite">Checking your session…</p>
<section id="login" class="panel" hidden><h2>Sign in</h2><p>Access is limited to invited accounts. Public registration is not available here.</p>
<form id="login-form"><label for="email">Email</label><input id="email" type="email" autocomplete="username" required maxlength="254"><label for="password">Password</label><input id="password" type="password" autocomplete="current-password" required minlength="12" maxlength="256"><button>Sign in</button></form></section>
<section id="workspace" hidden><div class="grid"><div class="metric">Saved websites<strong id="count">0 / 5</strong></div><div class="metric">Target interval<strong>15 min</strong></div></div>
<section class="panel" aria-labelledby="getting-started"><h2 id="getting-started">Getting started</h2><ol><li>Ask your SiteGuard operator to approve the exact website URL.</li><li>Add the approved website below.</li><li>Wait for the first monitoring result, then review availability and certificate status.</li><li>When an audit is available, open View recommendations to review improvements and download a report.</li></ol><p>Monitoring and audits depend on the pilot worker being enabled. Results are sampled checks, not a guaranteed uptime service.</p></section><div class="panel"><h2>Add a website</h2><p>Private pilot: ask the operator to approve each exact website URL for your account before adding it. Only submit websites you own or are authorised to monitor. Do not include query strings or secrets in URLs. Results appear only when the monitoring worker is enabled.</p><form id="site-form"><label for="url">Website URL</label><input id="url" type="url" maxlength="2048" placeholder="https://yourwebsite.com" required><button id="add">Add website</button></form></div>
<div class="toolbar"><button id="refresh" class="secondary">Refresh results</button><button id="logout" class="secondary">Sign out</button></div><h2>Your websites</h2><p>Results refresh every 30 seconds while this page is visible.</p><div id="sites"></div><h2>Recent alerts</h2><p>Check this dashboard for alerts. Email notifications are available only when enabled by the operator for a verified recipient; delivery is not guaranteed.</p><div id="alerts"></div></section>
<noscript><p>JavaScript is required to use this workspace.</p></noscript></main></body></html>"""

JS = """'use strict';
const $ = id => document.getElementById(id);
let signedIn = false, busy = false, siteCount = 0, siteLimit = 5;
let auditOpen = false;
function message(text) { $('message').textContent = text; }
function showLogin(text) {
    signedIn = false; siteCount = 0; auditOpen = false;
    $('sites').replaceChildren(); $('alerts').replaceChildren(); $('url').value = ''; $('password').value = '';
    $('workspace').hidden = true; $('login').hidden = false; message(text);
}
function unavailable() {
    showLogin('Customer access is currently disabled.');
    $('login').hidden = true;
}
async function request(path, method = 'GET', data) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
        const options = {method, credentials:'same-origin', cache:'no-store', signal:controller.signal, redirect:'error'};
        if (data !== undefined) {
            options.headers = {'Content-Type':'application/json'};
            options.body = JSON.stringify(data);
        }
        const response = await fetch('/api/customer/' + path, options);
        if (response.status === 401) throw Object.assign(new Error('Please sign in again.'), {status:401});
        if (!response.ok) throw Object.assign(new Error('Request unsuccessful.'), {status:response.status});
        return await response.json();
    } finally { clearTimeout(timeout); }
}
function node(tag, text, className) {
    const el = document.createElement(tag); el.textContent = text;
    if (className) el.className = className;
    return el;
}
function render(sites, history, domains) {
    siteCount = sites.length;
    $('count').textContent = siteCount + ' / ' + siteLimit;
    const list = $('sites'); list.replaceChildren();
    if (!sites.length) list.append(node('p','No websites added yet. Ask your operator to approve a website, then add it using the form above.'));
    for (const site of sites) {
        const card = node('article','');
        card.append(node('h2',site.url));
        const checks = history.flatMap(snapshot => snapshot.results.filter(check => check.site_id === site.id).map(check => ({...check, at:snapshot.checked_at})));
        const last = checks[0];
        if (last) {
            card.append(node('strong',last.healthy ? 'Healthy at last check' : 'Unhealthy at last check',last.healthy?'good':'bad'));
            const at = Date.parse(last.at);
            const date = Number.isFinite(at) ? new Date(at).toLocaleString() : 'Unknown';
            card.append(node('p','HTTP: ' + (last.status ?? 'Unavailable') + ' · Response: ' + (Number.isFinite(last.response_ms) ? last.response_ms + ' ms' : 'Unavailable')));
            const cert = last.certificate;
            if (cert && (cert.status === 'valid' || cert.status === 'warning')) {
                card.append(node('p', cert.status === 'warning' ? 'SSL certificate: expires soon' : 'SSL certificate: valid at last check', cert.status === 'warning' ? 'bad' : 'good'));
                const expires = Date.parse(cert.expires_at);
                if (Number.isFinite(expires)) card.append(node('p','Certificate expiry: ' + new Date(expires).toLocaleString()));
                if (Number.isInteger(cert.days_remaining)) card.append(node('p','Days remaining at last check: ' + cert.days_remaining));
            } else if (cert && cert.status === 'error') {
                card.append(node('p','SSL/TLS verification failed. The certificate may be expired, invalid or the TLS connection may have failed.','bad'));
            } else if (cert && cert.status === 'not_applicable') {
                card.append(node('p','SSL certificate: not applicable (HTTP target).'));
            } else {
                card.append(node('p','SSL certificate: no verified result available.'));
            }
            card.append(node('p','Last check: ' + date));
            if (!Number.isFinite(at) || Date.now()-at > 45*60000 || at-Date.now() > 60000) card.append(node('p','Monitoring result may be stale.','bad'));
            const available = 100*checks.filter(c => c.healthy === true).length/checks.length;
            card.append(node('p','Observed availability: '+available.toFixed(1)+'% ('+checks.length+' recent checks; not time-based uptime).'));
        } else card.append(node('p','Waiting for the first monitoring result. If this persists, ask your operator whether monitoring is enabled.'));
        const domain = domains.get(site.id);
        card.append(node('h3','Domain protection'));
        const domainLabels = {valid:'Valid at last check',warning:'Expires soon',expired:'Expiry date passed',unavailable:'Unavailable'};
        if (!domain) card.append(node('p','Domain protection not enabled or unavailable.'));
        else {
            card.append(node('p',(domain.domain || 'Awaiting domain configuration')+' · '+(Object.hasOwn(domainLabels,domain.state)?domainLabels[domain.state]:'Unavailable')));
            if (domain.manual_renewal_date) card.append(node('p','Manually supplied renewal date (not registry verified): '+domain.manual_renewal_date));
            const expiry = Date.parse(domain.expires_at);
            if (Number.isFinite(expiry)) card.append(node('p','Registration expiry: '+new Date(expiry).toLocaleString()));
            const checked = Date.parse(domain.checked_at);
            if (Number.isFinite(checked)) {
                card.append(node('small','Domain last checked: '+new Date(checked).toLocaleString()));
                if (Date.now()-checked>48*3600000) card.append(node('p','Domain result may be stale.','bad'));
            }
        }
        const remove = node('button','Remove website','secondary');
        remove.type = 'button';
        remove.addEventListener('click',() => {
            if (window.confirm('Remove this website from your workspace?')) void action(async () => {
                await request('sites/'+encodeURIComponent(site.id),'DELETE');
                await refresh(); message('Website removed.');
            });
        });
        const audit = node('button','View audit history','secondary');
        audit.type = 'button';
        const report = node('div','');
        audit.addEventListener('click', () => void action(async () => {
            auditOpen = true;
            report.replaceChildren();
            let data;
            try { data = await request('sites/'+encodeURIComponent(site.id)+'/audits'); }
            catch (error) {
                if (error.status === 404) { report.append(node('p','Website audits are not enabled yet.')); return; }
                throw error;
            }
            report.append(node('h3','Website audit history'));
            if (!data.audits.length) report.append(node('p','No audit results available yet.'));
            const labels = {page_title:'Page title',meta_description:'Meta description',canonical:'Canonical URL',viewport:'Mobile viewport',hsts_present:'HSTS header',csp_present:'Content Security Policy',nosniff_present:'NoSniff header'};
            for (const entry of data.audits) {
                const section = node('section','');
                const at = Date.parse(entry.checked_at);
                section.append(node('h4',Number.isFinite(at)?new Date(at).toLocaleString():'Time unavailable'));
                if (entry.state !== 'assessed') section.append(node('p','Assessment unavailable — no score.'));
                else {
                    const a = entry.assessment;
                    section.append(node('strong','Metadata and header presence: '+a.passed+'/'+a.total+' ('+a.presence_score+'/100)'));
                    for (const [key,label] of Object.entries(labels)) section.append(node('p',label+': '+(a.checks[key]?'Present':'Review')));
                    section.append(node('p',a.discovery.possible_noindex?'Possible indexing restriction — review intent.':'No matching indexing restriction detected.'));
                    section.append(node('p',a.discovery.jsonld_tag_present?'Structured data tag detected (not validated).':'Structured data tag not detected.'));
                    section.append(node('small','Presence checks only, not a security certification or ranking prediction.'));
                }
                report.append(section);
            }
        },'Unable to load audit history.'));
        const closeAudit = node('button','Close audit history','secondary');
        closeAudit.type = 'button';
        closeAudit.addEventListener('click', () => { report.replaceChildren(); auditOpen = false; });
        const recommendations = node('button','View recommendations','secondary');
        recommendations.type = 'button';
        recommendations.addEventListener('click', () => void action(async () => {
            auditOpen = true;
            report.replaceChildren();
            let data;
            try { data = await request('sites/'+encodeURIComponent(site.id)+'/report'); }
            catch (error) {
                if (error.status === 404) { report.append(node('p','No website report available yet. Audits may be disabled or the first assessment may still be pending.')); return; }
                throw error;
            }
            const result = data.report;
            report.append(node('h3','Website recommendations'));
            const at = Date.parse(data.checked_at);
            report.append(node('p','Assessment time: '+(Number.isFinite(at)?new Date(at).toLocaleString():'Unavailable')));
            if (result.state !== 'assessed') {
                report.append(node('p','Assessment unavailable — no conclusions can be drawn.'));
                return;
            }
            const a = result.assessment;
            report.append(node('strong','Metadata and header presence: '+a.passed+'/'+a.total+' ('+a.presence_score+'/100)'));
            const priorities = {review_first:'Review first',review:'Review',optional:'Optional'};
            const items = node('ul','');
            for (const item of result.recommendations) {
                const priority = Object.hasOwn(priorities,item.priority)?priorities[item.priority]:'Review';
                items.append(node('li',priority+' · '+item.category+': '+item.action));
            }
            if (result.recommendations.length) report.append(items);
            else report.append(node('p','No recommendations from these limited checks.'));
            report.append(node('small',result.limitations));
            const download = node('a','Download latest report (.txt)');
            download.href = '/api/customer/sites/'+encodeURIComponent(site.id)+'/report/download';
            download.download = 'siteguard-report.txt';
            download.style.color = '#80e6bf';
            report.append(node('p',''));
            report.lastChild.append(download);
        },'Unable to load website recommendations.'));
        closeAudit.textContent = 'Close audit or recommendations';
        card.append(audit, recommendations, closeAudit, report, remove); list.append(card);
    }
}
function setBusy(value) {
    busy = value;
    document.querySelectorAll('button').forEach(button => {button.disabled = value;});
    $('add').disabled = value || siteCount >= siteLimit;
}
function renderAlerts(alerts) {
    const list = $('alerts'); list.replaceChildren();
    const labels = {domain_manual_renewal:'Manually supplied domain renewal reminder',domain_expiring:'Domain registration expiry warning',website_incident:'Repeated unsuccessful checks',website_recovered:'Website check recovered',ssl_expiring:'SSL certificate expires soon',tls_failure:'TLS verification failed',tls_restored:'TLS verification restored'};
    if (!alerts.length) list.append(node('p','No recent alerts.'));
    for (const alert of alerts) {
        const card = node('article','');
        const recovery = alert.kind === 'website_recovered' || alert.kind === 'tls_restored';
        card.append(node('strong',Object.hasOwn(labels,alert.kind) ? labels[alert.kind] : 'Monitoring alert',recovery?'good':'bad'));
        card.append(node('p',alert.url));
        const at = Date.parse(alert.created_at);
        card.append(node('small',Number.isFinite(at) ? new Date(at).toLocaleString() : 'Time unavailable'));
        list.append(card);
    }
}
async function refresh() {
    auditOpen = false;
    const [sites, history, alerts, allowance] = await Promise.all([request('sites'),request('history'),request('alerts'),request('allowance')]);
    siteLimit = allowance.site_limit;
    const domains = new Map(await Promise.all(sites.sites.map(async site => {
        try { return [site.id,await request('sites/'+encodeURIComponent(site.id)+'/domain')]; }
        catch (error) { if (error.status===401) throw error; return [site.id,null]; }
    })));
    render(sites.sites,history.snapshots,domains);
    renderAlerts(alerts.alerts);
    signedIn = true; $('login').hidden = true; $('workspace').hidden = false;
    message('');
}
async function action(fn, fallback = 'Unable to complete request. Please try again.') {
    if (busy) return;
    setBusy(true);
    try { await fn(); }
    catch (error) {
        if (error.status === 401) showLogin('Please sign in.');
        else if (error.status === 404) {
            // A missing site need not mean the entire customer API is disabled.
            if (signedIn) {
                try { await refresh(); message(fallback); }
                catch (refreshError) {
                    if (refreshError.status === 404) unavailable();
                    else if (refreshError.status === 401) showLogin('Please sign in.');
                    else message('Refresh failed; results may be stale.');
                }
            } else unavailable();
        }
        else if (error.status === 429) message('Too many attempts. Please try again later.');
        else message(fallback);
    } finally { setBusy(false); }
}
$('login-form').addEventListener('submit', event => {
    event.preventDefault();
    void action(async () => {
        try { await request('login','POST',{email:$('email').value,password:$('password').value}); }
        finally { $('password').value = ''; }
        await refresh();
    },'Unable to sign in. Check your details.');
});
$('site-form').addEventListener('submit',event => {
    event.preventDefault();
    void action(async () => {
        await request('sites','POST',{url:$('url').value});
        $('url').value=''; await refresh(); message('Website saved. Monitoring results will appear after the worker completes a check.');
    },'Unable to add website. Check operator approval, the URL and your website allowance.');
});
$('refresh').addEventListener('click',() => void action(refresh,'Refresh failed; results may be stale.'));
$('logout').addEventListener('click',() => void action(async () => {
    await request('logout','POST'); showLogin('Signed out.');
},'Sign-out failed. Please retry.'));
void action(refresh);
setInterval(() => { if (signedIn && !document.hidden && !auditOpen) void action(refresh,'Refresh failed; results may be stale.'); },30000);
"""

@router.get("/customer", include_in_schema=False)
def customer_page():
    return HTMLResponse(HTML, headers=HEADERS)

@router.get("/customer.js", include_in_schema=False)
def customer_script():
    return Response(JS, media_type="application/javascript", headers=HEADERS)
