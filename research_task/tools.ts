// A TypeScript port of research_task/tools.py. It must return the same text as the Python tools,
// because the golden tests compare tool outputs exactly. Change both files together.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

export const CORPUS_DIR = join(import.meta.dirname, 'corpus');
const MAX_HITS = 2;
const MAX_EXPRESSION_LENGTH = 200;

// A small recursive-descent parser instead of eval(): numbers, + - * / % **, parentheses, nothing else.
function evaluate(source: string): number {
  const tokens = source.match(/\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+|\*\*|[-+*/%()]|\S/g) ?? [];
  let pos = 0;
  const peek = () => tokens[pos];
  const take = () => tokens[pos++];

  const atom = (): number => {
    const token = take();
    if (token === '(') {
      const value = expr();
      if (take() !== ')') throw new Error('missing closing parenthesis');
      return value;
    }
    if (token !== undefined && /^[\d.]/.test(token)) return Number(token);
    throw new Error(`unsupported syntax: ${token ?? 'end of input'}`);
  };
  const power = (): number => {
    const base = atom();
    if (peek() !== '**') return base;
    take();
    const exponent = unary();
    if (Math.abs(exponent) > 100) throw new Error('exponent too large');
    return base ** exponent;
  };
  const unary = (): number => {
    if (peek() === '-' || peek() === '+') {
      const sign = take() === '-' ? -1 : 1;
      return sign * unary();
    }
    return power();
  };
  const term = (): number => {
    let value = unary();
    while (peek() === '*' || peek() === '/' || peek() === '%') {
      const op = take();
      const right = unary();
      if (op !== '*' && right === 0) throw new Error(op === '/' ? 'division by zero' : 'modulo by zero');
      // Python's % takes the sign of the divisor; match it so both ports agree.
      value = op === '*' ? value * right : op === '/' ? value / right : value - right * Math.floor(value / right);
    }
    return value;
  };
  const expr = (): number => {
    let value = term();
    while (peek() === '+' || peek() === '-') value = take() === '+' ? value + term() : value - term();
    return value;
  };

  const value = expr();
  if (pos !== tokens.length) throw new Error(`unsupported syntax: ${peek()}`);
  return value;
}

export function calculator(expression: string): string {
  if (expression.length > MAX_EXPRESSION_LENGTH) return 'error: expression too long';
  let value: number;
  try {
    value = evaluate(expression.replaceAll(',', ''));
  } catch (error) {
    return `error: ${(error as Error).message}`;
  }
  // Round off float noise the same way the Python port does (round to 10 decimal places).
  return String(Math.round(value * 1e10) / 1e10);
}

const STOPWORDS = new Set(
  'a an and are as at be by do does for from how in is it of on or per the to we what when which who why with'.split(' '),
);
const SUFFIXES: [string, string][] = [['ies', 'y'], ['ied', 'y'], ['ing', ''], ['ed', ''], ['es', ''], ['s', '']];

function stem(word: string): string {
  if (word.length > 4) {
    for (const [suffix, replacement] of SUFFIXES) {
      if (word.endsWith(suffix)) return word.slice(0, -suffix.length) + replacement;
    }
  }
  return word;
}

function terms(text: string): string[] {
  return (text.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((t) => !STOPWORDS.has(t)).map(stem);
}

interface Note {
  name: string;
  title: string;
  paragraphs: string[];
}

let corpus: Note[] | undefined;

function loadCorpus(): Note[] {
  corpus ??= readdirSync(CORPUS_DIR)
    .filter((name) => name.endsWith('.md'))
    .sort()
    .map((name) => {
      const lines = readFileSync(join(CORPUS_DIR, name), 'utf8').trim().split('\n');
      const title = lines[0].replace(/^[#\s]+/, '').trim();
      const paragraphs = lines
        .slice(1)
        .join('\n')
        .split('\n\n')
        .map((p) => p.trim())
        .filter((p) => p && !p.startsWith('#'));
      return { name, title, paragraphs };
    });
  return corpus;
}

const overlap = (a: Set<string>, b: string[]) => new Set(b.filter((t) => a.has(t))).size;

export function searchDocs(query: string): string {
  const queryTerms = new Set(terms(query));
  const hits: { score: number; name: string; title: string; excerpt: string }[] = [];
  for (const { name, title, paragraphs } of loadCorpus()) {
    const paraScores = paragraphs.map((p) => overlap(queryTerms, terms(p)));
    const score = 3 * overlap(queryTerms, terms(title)) + paraScores.reduce((sum, s) => sum + s, 0);
    if (score) {
      const best = paragraphs
        .map((_, i) => i)
        .sort((a, b) => paraScores[b] - paraScores[a])
        .slice(0, 2)
        .sort((a, b) => a - b);
      hits.push({ score, name, title, excerpt: best.map((i) => paragraphs[i]).join(' ') });
    }
  }
  if (hits.length === 0) return 'No matching notes.';
  hits.sort((a, b) => b.score - a.score || (a.name < b.name ? -1 : 1));
  const cutoff = hits[0].score / 2;
  return hits
    .slice(0, MAX_HITS)
    .filter((h) => h.score >= cutoff)
    .map((h) => `source: ${h.name}\ntitle: ${h.title}\nexcerpt: ${h.excerpt.split(/\s+/).join(' ')}`)
    .join('\n\n');
}
