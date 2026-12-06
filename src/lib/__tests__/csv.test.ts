import { describe, it, expect } from 'vitest';
import { sanitizeCsvCell, generateCsv } from '../csv';

describe('CSV Formula Injection Defense (CWE-1236)', () => {
  it('prefixes cells starting with = with a single quote', () => {
    expect(sanitizeCsvCell('=cmd|\'/C calc\'!A0')).toBe('"\'=cmd|\'/C calc\'!A0"');
    expect(sanitizeCsvCell('=1+1')).toBe('"\'=1+1"');
  });

  it('prefixes cells starting with + with a single quote', () => {
    expect(sanitizeCsvCell('+1234567890')).toBe('"\' +1234567890"'.replace(' ', ''));
    expect(sanitizeCsvCell('+cmd|')).toBe('"\' +cmd|"'.replace(' ', ''));
  });

  it('prefixes cells starting with - with a single quote', () => {
    expect(sanitizeCsvCell('-5')).toBe('"\' -5"'.replace(' ', ''));
    expect(sanitizeCsvCell('-2+3*cmd|')).toBe('"\' -2+3*cmd|"'.replace(' ', ''));
  });

  it('prefixes cells starting with @ with a single quote', () => {
    expect(sanitizeCsvCell('@SUM(1,2)')).toBe('"\'@SUM(1,2)"');
    expect(sanitizeCsvCell('@admin')).toBe('"\'@admin"');
  });

  it('prefixes cells starting with tab or carriage return', () => {
    expect(sanitizeCsvCell('\t=1+1')).toBe('"\'\t=1+1"');
    expect(sanitizeCsvCell('\r=1+1')).toBe('"\'\r=1+1"');
  });

  it('leaves normal alphanumeric cells untouched aside from quotes', () => {
    expect(sanitizeCsvCell('Expired X.509 TLS Certificate')).toBe('"Expired X.509 TLS Certificate"');
    expect(sanitizeCsvCell('RS-2026-0024')).toBe('"RS-2026-0024"');
    expect(sanitizeCsvCell(7.4)).toBe('"7.4"');
  });

  it('escapes existing double quotes properly', () => {
    expect(sanitizeCsvCell('Server "nginx" exposed')).toBe('"Server ""nginx"" exposed"');
    expect(sanitizeCsvCell('="hello"')).toBe('"\'=""hello"""');
  });

  it('handles null and undefined', () => {
    expect(sanitizeCsvCell(null)).toBe('""');
    expect(sanitizeCsvCell(undefined)).toBe('""');
  });

  it('generates fully escaped CSV for findings dataset', () => {
    const findings = [
      { id: 'FND-1', title: 'Normal Finding', cvss: 5.0 },
      { id: 'FND-2', title: '=HYPERLINK("http://evil.com")', cvss: 7.5 },
      { id: 'FND-3', title: '+Malicious Payload', cvss: 9.0 },
    ];

    const csv = generateCsv(
      [
        { key: 'id', label: 'ID' },
        { key: 'title', label: 'Title' },
        { key: 'cvss', label: 'CVSS' },
      ],
      findings
    );

    expect(csv).toContain('"ID","Title","CVSS"');
    expect(csv).toContain('"FND-1","Normal Finding","5"');
    expect(csv).toContain('"FND-2","\'=HYPERLINK(""http://evil.com"")","7.5"');
    expect(csv).toContain('"FND-3","\'+Malicious Payload","9"');
  });
});
