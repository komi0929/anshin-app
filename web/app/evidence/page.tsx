// web/app/evidence/page.tsx
'use client';

import React, { useEffect, useMemo, useState } from 'react';

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';

type ProbeResult = {
  query: string;
  checked_allergens: string[];
  context: string;
  top3: any[];
  meta: {
    status: string;
    zero_state: boolean;
    reason: string;
    counters: {
      youtube_blocked: number;
      safety_filtered: number;
      templated_filtered: number;
      top10_count: number;
    };
    mmr_applied?: boolean;
  };
  debug?: {
    kept_count: number;
    all_kept_titles: string[];
    mmr_removed_titles?: string[];
  };
};

export default function EvidencePage() {
  const [q, setQ] = useState('小麦 なし ケーキ');
  const [allergens, setAllergens] = useState('wheat');
  const [context, setContext] = useState('time');
  const [limit, setLimit] = useState(10);

  const [health, setHealth] = useState<any>(null);
  const [data, setData] = useState<ProbeResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const probeUrl = useMemo(() => {
    const u = new URL(`${API_BASE}/api/v1/probe`);
    u.searchParams.set('q', q);
    u.searchParams.set('allergens', allergens);
    u.searchParams.set('context', context);
    u.searchParams.set('limit', String(limit));
    u.searchParams.set('debug', '1');
    return u.toString();
  }, [q, allergens, context, limit]);

  async function loadHealth() {
    try {
      const r = await fetch(`${API_BASE}/api/v1/health`);
      const j = await r.json();
      setHealth(j);
    } catch (e: any) {
      // health はなくても続行
      console.warn('health error', e);
    }
  }

  async function runProbe() {
    setLoading(true);
    setErr(null);
    try {
      const r = await fetch(probeUrl);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const j = (await r.json()) as ProbeResult;
      setData(j);
    } catch (e: any) {
      setErr(String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadHealth();
    runProbe();
    // 初回に一度
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ padding: 16, fontFamily: 'system-ui, sans-serif' }}>
      <h1 style={{ fontSize: 20, fontWeight: 700, marginBottom: 8 }}>
        Evidence Board（内訳表示）
      </h1>

      {/* 上部メタ */}
      <div
        style={{
          background: '#f7f7f7',
          padding: 12,
          borderRadius: 8,
          marginBottom: 12,
        }}
      >
        <div style={{ marginBottom: 4 }}>
          <b>API BASE:</b> {API_BASE}
        </div>
        <div style={{ marginBottom: 4 }}>
          <b>pipeline_version:</b>{' '}
          {health?.pipeline_version ?? '(取得中／未設定)'}
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <a
            href={`${API_BASE}/api/v1/health`}
            target="_blank"
            rel="noreferrer"
            style={{ color: '#0a58ca' }}
          >
            /health を開く
          </a>
          <a
            href={probeUrl}
            target="_blank"
            rel="noreferrer"
            style={{ color: '#0a58ca' }}
          >
            生の /probe JSON を開く
          </a>
        </div>
      </div>

      {/* 入力フォーム */}
      <div
        style={{
          display: 'grid',
          gap: 8,
          gridTemplateColumns: '1fr 160px 120px 100px auto',
          alignItems: 'center',
          marginBottom: 12,
        }}
      >
        <label style={{ display: 'contents' }}>
          <span>キーワード</span>
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            style={{ padding: 8, border: '1px solid #ccc', borderRadius: 6 }}
          />
          <span>アレルゲン</span>
          <input
            value={allergens}
            onChange={(e) => setAllergens(e.target.value)}
            style={{ padding: 8, border: '1px solid #ccc', borderRadius: 6 }}
          />
          <span>文脈</span>
          <input
            value={context}
            onChange={(e) => setContext(e.target.value)}
            style={{ padding: 8, border: '1px solid #ccc', borderRadius: 6 }}
          />
          <span>件数</span>
          <input
            type="number"
            min={1}
            max={20}
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            style={{ padding: 8, width: 80, border: '1px solid #ccc', borderRadius: 6 }}
          />
          <button
            onClick={runProbe}
            disabled={loading}
            style={{
              padding: '8px 12px',
              borderRadius: 8,
              border: '1px solid #0a58ca',
              background: loading ? '#d8e3ff' : '#e7f0ff',
              cursor: 'pointer',
            }}
          >
            {loading ? '読み込み中…' : '実行'}
          </button>
        </label>
      </div>

      {/* カウンタ */}
      {data?.meta && (
        <div
          style={{
            border: '1px solid #eee',
            borderRadius: 8,
            padding: 12,
            marginBottom: 12,
          }}
        >
          <div style={{ marginBottom: 6 }}>
            <b>結果ステータス:</b> {data.meta.status}（zero_state:
            {String(data.meta.zero_state)}）
          </div>
          <div style={{ marginBottom: 6 }}>
            <b>MMR適用:</b> {String(data.meta.mmr_applied ?? false)}
          </div>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <span>
              youtube_blocked: {data.meta.counters.youtube_blocked}
            </span>
            <span>安全フィルタ: {data.meta.counters.safety_filtered}</span>
            <span>テンプレ排除: {data.meta.counters.templated_filtered}</span>
            <span>候補総数: {data.meta.counters.top10_count}</span>
          </div>
          {data?.debug?.mmr_removed_titles &&
            data.debug.mmr_removed_titles.length > 0 && (
              <div style={{ marginTop: 6 }}>
                <b>MMRで除外:</b>{' '}
                {data.debug.mmr_removed_titles.join(' / ')}
              </div>
            )}
        </div>
      )}

      {/* 候補テーブル */}
      <div style={{ overflowX: 'auto' }}>
        <table
          style={{
            width: '100%',
            borderCollapse: 'collapse',
            fontSize: 14,
          }}
        >
          <thead>
            <tr style={{ background: '#f0f4ff' }}>
              <th style={th}>#</th>
              <th style={th}>タイトル</th>
              <th style={th}>Safety</th>
              <th style={th}>Type</th>
              <th style={th}>Score</th>
              <th style={th}>内訳</th>
            </tr>
          </thead>
          <tbody>
            {(data?.top3 ?? []).map((c, i) => {
              const bd = c.score_breakdown || {};
              const typeFailed =
                (c.type?.failed ?? []).length > 0
                  ? `× ${c.type.failed.join(', ')}`
                  : '—';
              const typeScore =
                c.type?.score != null ? `${c.type.score}/10` : '—';
              const safety =
                c.safety?.status === 'ok'
                  ? `ok (${c.safety.confidence})`
                  : `ng`;

              return (
                <tr key={i} style={{ borderTop: '1px solid #eee' }}>
                  <td style={td}>{i + 1}</td>
                  <td style={td}>
                    <div style={{ display: 'flex', flexDirection: 'column' }}>
                      <a
                        href={c.url}
                        target="_blank"
                        rel="noreferrer"
                        style={{ color: '#0a58ca', textDecoration: 'none' }}
                      >
                        {c.title}
                      </a>
                      <div style={{ color: '#666', fontSize: 12 }}>
                        {c.ingredients ? `材料点数: ${c.ingredients.length}` : ''}
                      </div>
                    </div>
                  </td>
                  <td style={td}>{safety}</td>
                  <td style={td}>
                    {typeScore}
                    <div style={{ color: '#666', fontSize: 12 }}>{typeFailed}</div>
                  </td>
                  <td style={td}>
                    <b>{c.score?.toFixed(3)}</b>
                  </td>
                  <td style={td}>
                    safety {bd.safety ?? '-'} / trust {bd.trust ?? '-'} / context{' '}
                    {bd.context ?? '-'} / popularity {bd.popularity ?? '-'}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* 何かあればエラー表示 */}
      {err && (
        <div style={{ color: '#b00020', marginTop: 12 }}>
          エラー: {err}
        </div>
      )}
    </div>
  );
}

const th: React.CSSProperties = {
  textAlign: 'left',
  padding: '10px 8px',
  borderBottom: '1px solid #e5e7eb',
  whiteSpace: 'nowrap',
};
const td: React.CSSProperties = {
  padding: '10px 8px',
  verticalAlign: 'top',
  whiteSpace: 'nowrap',
};
