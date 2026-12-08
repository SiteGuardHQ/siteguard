const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { test } = require('node:test');
const { runInNewContext } = require('node:vm');

const html = readFileSync(new URL('../demo/live.html', require('node:url').pathToFileURL(__filename)), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const primaryUrl = 'https://siteguardhq.duckdns.org/api/public/live';
const backupUrl = './live-results.json';
const now = Date.parse('2026-12-07T12:00:00Z');

function element() {
    return {
        textContent: '',
        children: [],
        replaceChildren() { this.children = []; },
        append(...children) { this.children.push(...children); },
        addEventListener(_, handler) { this.click = handler; }
    };
}

async function show(primary, backup) {
    const calls = [];
    const elements = Object.fromEntries(['notice', 'source', 'metrics', 'refresh'].map(id => [id, element()]));
    class FixedDate extends Date { static now() { return now; } }
    runInNewContext(script, {
        document: {getElementById: id => elements[id], createElement: element},
        fetch: async url => {
            calls.push(url);
            const fixture = { [primaryUrl]: primary, [backupUrl]: backup }[url];
            if (!fixture) throw new Error('Fixture unavailable');
            const [minutes, status] = fixture;
            return {ok: true, json: async () => ({
                url: 'https://example.com', checked_at: new Date(now - minutes * 60000).toISOString(),
                healthy: true, status, certificate: {status: 'valid'}
            })};
        },
        Date: FixedDate, AbortController, setTimeout, clearTimeout, setInterval() {}
    });
    await new Promise(setImmediate);
    assert.equal(elements.refresh.disabled, false);
    return {
        calls, source: elements.source.textContent, notice: elements.notice.textContent,
        status: elements.metrics.children[3]?.textContent
    };
}

test('fresh primary renders without fetching the backup', async () => {
    const d = await show([45, 201], [1, 202]);
    assert.deepEqual(d.calls, [primaryUrl]);
    assert.match(d.source, /Oracle Cloud.*primary/);
    assert.match(d.notice, /^Latest measurement/);
    assert.equal(d.status, 201);
});

test('stale primary yields to the newer backup with a truthful label', async () => {
    const d = await show([46, 201], [1, 202]);
    assert.deepEqual(d.calls, [primaryUrl, backupUrl]);
    assert.match(d.source, /GitHub Actions.*Oracle measurement stale/);
    assert.match(d.notice, /^Latest measurement/);
    assert.equal(d.status, 202);
});

test('newer but stale backup remains marked stale', async () => {
    const d = await show([80, 201], [60, 202]);
    assert.match(d.source, /GitHub Actions/);
    assert.match(d.notice, /^Stale measurement/);
    assert.equal(d.status, 202);
});

test('stale primary remains visible if the backup is missing, equal, or older', async () => {
    for (const backup of [null, [60, 202], [61, 202]]) {
        const d = await show([60, 201], backup);
        assert.deepEqual(d.calls, [primaryUrl, backupUrl]);
        assert.match(d.source, /Oracle Cloud.*primary/);
        assert.match(d.notice, /^Stale measurement/);
        assert.equal(d.status, 201);
    }
});

test('existing unavailable-source labels remain accurate', async () => {
    const backup = await show(null, [1, 202]);
    assert.match(backup.source, /GitHub Actions.*Oracle unavailable/);
    assert.equal(backup.status, 202);
    const neither = await show(null, null);
    assert.equal(neither.source, '');
    assert.match(neither.notice, /^Neither monitoring source/);
});
