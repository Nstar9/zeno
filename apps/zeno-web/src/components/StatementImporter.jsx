import { useState } from 'react';
import { useDropzone } from 'react-dropzone';

import api from '../services/api';

/**
 * Import a bank statement file.
 *
 * The interesting case is not the happy path. When the parser cannot tell
 * whether 03/04/2026 means 3 April or 4 March, it refuses rather than guessing
 * -- because a wrong guess moves transactions into a different tax quarter.
 * This component turns that refusal into a question the customer can answer,
 * instead of a dead end.
 *
 * It also shows every assumption the parser made, so a misread is caught here
 * rather than in April.
 */

const DATE_FORMATS = [
  { id: 'DD/MM/YYYY', label: 'Day first — 03/04/2026 is 3 April' },
  { id: 'MM/DD/YYYY', label: 'Month first — 03/04/2026 is 4 March' },
];

export default function StatementImporter({ onClose, onSuccess }) {
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [needsDateFormat, setNeedsDateFormat] = useState(false);
  const [dateFormat, setDateFormat] = useState('');
  const [result, setResult] = useState(null);

  const upload = async (chosen, format) => {
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('file', chosen);
      if (format) form.append('date_format', format);

      const { data } = await api.post('/bank/statements', form);
      setResult(data);
    } catch (err) {
      const body = err.response?.data || {};
      const message = body.message || 'Could not read that file.';
      setError(message);
      // The parser says so explicitly when day/month order is unresolvable.
      // That is a question, not a failure.
      if (/day\/month or month\/day/i.test(message)) {
        setNeedsDateFormat(true);
      }
    } finally {
      setBusy(false);
    }
  };

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: { 'text/csv': ['.csv'], 'text/plain': ['.txt'], 'application/vnd.ms-excel': ['.csv'] },
    maxFiles: 1,
    disabled: busy,
    onDrop: (accepted) => {
      const chosen = accepted[0];
      if (!chosen) return;
      setFile(chosen);
      setNeedsDateFormat(false);
      upload(chosen, null);
    },
  });

  return (
    <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.5)', backdropFilter: 'blur(3px)', zIndex: 50, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
      <div style={{ background: 'var(--overlay)', border: '1px solid var(--cardbd)', borderRadius: 16, boxShadow: '0 24px 60px -20px rgba(0,0,0,.6)', width: '100%', maxWidth: 540, maxHeight: '90vh', overflowY: 'auto' }}>
        <div style={{ padding: '20px 22px', borderBottom: '1px solid var(--line2)', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
          <div>
            <h2 style={{ fontFamily: "'Bricolage Grotesque'", fontWeight: 700, fontSize: 19, color: 'var(--hd)', margin: 0 }}>
              Import a bank statement
            </h2>
            <p style={{ fontSize: 13, color: 'var(--sub)', margin: '6px 0 0', lineHeight: 1.55 }}>
              Works with any bank, anywhere. Export your transactions as CSV —
              most banks call it “download transactions” or “export statement”.
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close"
            style={{ background: 'none', border: 'none', color: 'var(--mut)', fontSize: 22, cursor: 'pointer', lineHeight: 1 }}>×</button>
        </div>

        <div style={{ padding: 22 }}>
          {result ? (
            <div>
              <p style={{ fontSize: 15, fontWeight: 600, color: 'var(--txt)', margin: 0 }}>
                Imported {result.imported} transaction{result.imported === 1 ? '' : 's'}.
              </p>
              {(result.duplicates_skipped > 0 || result.rows_skipped > 0) && (
                <p style={{ fontSize: 13, color: 'var(--sub)', margin: '7px 0 0' }}>
                  {result.duplicates_skipped > 0 && `${result.duplicates_skipped} already imported. `}
                  {result.rows_skipped > 0 && `${result.rows_skipped} row${result.rows_skipped === 1 ? '' : 's'} could not be read.`}
                </p>
              )}

              {/* Shown, never buried. A customer who spots a wrong assumption
                  here saves themselves a wrong tax number in April. */}
              {result.assumptions?.length > 0 && (
                <div style={{ marginTop: 16, padding: '13px 15px', background: 'var(--chip)', border: '1px solid var(--chipbd)', borderRadius: 10 }}>
                  <div style={{ font: "600 10px 'JetBrains Mono',monospace", letterSpacing: '.1em', textTransform: 'uppercase', color: 'var(--sub)' }}>
                    How Zeno read this file
                  </div>
                  <ul style={{ margin: '9px 0 0', paddingLeft: 17, fontSize: 13, color: 'var(--txt)', lineHeight: 1.6 }}>
                    {result.assumptions.map((a) => <li key={a}>{a}</li>)}
                  </ul>
                  <p style={{ fontSize: 12, color: 'var(--mut)', margin: '10px 0 0' }}>
                    If any of that looks wrong, the transactions will be wrong too — tell us and we will fix the import.
                  </p>
                </div>
              )}

              <button type="button" onClick={() => onSuccess?.(result)}
                style={{ marginTop: 20, width: '100%', font: "700 14px 'Hanken Grotesk',system-ui,sans-serif", background: 'var(--acc)', color: '#fff', border: 'none', padding: '12px', borderRadius: 10, cursor: 'pointer' }}>
                Done
              </button>
            </div>
          ) : needsDateFormat ? (
            <div>
              <p style={{ fontSize: 14, color: 'var(--txt)', margin: 0, lineHeight: 1.6 }}>
                Every date in this file could be read two ways, so Zeno will not
                guess — getting it wrong would put transactions in the wrong month.
              </p>
              <p style={{ fontSize: 13.5, color: 'var(--sub)', margin: '12px 0 14px' }}>
                Which does your bank use?
              </p>
              {DATE_FORMATS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  disabled={busy}
                  onClick={() => { setDateFormat(option.id); upload(file, option.id); }}
                  style={{
                    display: 'block', width: '100%', textAlign: 'left', marginBottom: 9,
                    font: "600 13.5px 'Hanken Grotesk',system-ui,sans-serif",
                    background: dateFormat === option.id ? 'var(--accSoft)' : 'var(--chip)',
                    color: 'var(--txt)',
                    border: `1px solid ${dateFormat === option.id ? 'var(--accBd)' : 'var(--chipbd)'}`,
                    padding: '12px 14px', borderRadius: 10, cursor: busy ? 'wait' : 'pointer',
                  }}
                >
                  {option.label}
                </button>
              ))}
              <p style={{ fontSize: 12, color: 'var(--mut)', margin: '12px 0 0', lineHeight: 1.55 }}>
                Re-exporting with ISO dates (2026-04-03) avoids this entirely.
              </p>
            </div>
          ) : (
            <>
              <div
                {...getRootProps()}
                style={{
                  border: `2px dashed ${isDragActive ? 'var(--acc)' : 'var(--chipbd)'}`,
                  borderRadius: 14, padding: '38px 20px', textAlign: 'center',
                  cursor: busy ? 'wait' : 'pointer',
                  background: isDragActive ? 'var(--accSoft)' : 'transparent',
                }}
              >
                <input {...getInputProps()} />
                <p style={{ fontSize: 14.5, fontWeight: 600, color: 'var(--txt)', margin: 0 }}>
                  {busy ? 'Reading your statement…' : isDragActive ? 'Drop it here' : 'Drop a CSV file, or click to choose'}
                </p>
                {!busy && (
                  <p style={{ fontSize: 12.5, color: 'var(--sub)', margin: '7px 0 0' }}>
                    Nothing is shared with your bank. Zeno only reads the file.
                  </p>
                )}
              </div>

              {error && (
                <div style={{ marginTop: 15, padding: '13px 15px', background: 'rgba(242,97,107,.08)', border: '1px solid rgba(242,97,107,.3)', borderRadius: 10 }}>
                  <p style={{ fontSize: 13.5, color: 'var(--txt)', margin: 0, lineHeight: 1.55 }}>{error}</p>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
