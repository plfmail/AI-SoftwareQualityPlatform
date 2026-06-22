import { describe, it, expect, beforeEach, vi } from 'vitest';
import { getInitialLanguage, LANGUAGE_STORAGE_KEY } from './useLanguage';

describe('getInitialLanguage', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('returns the stored language when valid', () => {
    localStorage.setItem(LANGUAGE_STORAGE_KEY, 'zh');
    expect(getInitialLanguage()).toBe('zh');
  });

  it('falls back to navigator language when nothing is stored (zh)', () => {
    vi.spyOn(navigator, 'language', 'get').mockReturnValue('zh-CN');
    expect(getInitialLanguage()).toBe('zh');
  });

  it('falls back to en for non-Chinese navigator language', () => {
    vi.spyOn(navigator, 'language', 'get').mockReturnValue('en-US');
    expect(getInitialLanguage()).toBe('en');
  });

  it('ignores garbage in storage and falls back', () => {
    localStorage.setItem(LANGUAGE_STORAGE_KEY, 'klingon');
    vi.spyOn(navigator, 'language', 'get').mockReturnValue('en-US');
    expect(getInitialLanguage()).toBe('en');
  });
});
