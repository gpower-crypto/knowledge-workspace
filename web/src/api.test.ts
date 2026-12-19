import {describe,it,expect} from 'vitest';
import {highlight,validUntil} from './api';
describe('source evidence offsets',()=>{
 it('uses Unicode code point positions',()=>expect(highlight('a😀bc',1,3)).toEqual(['a','😀b','c']));
 it('expires stale evidence',()=>expect(validUntil('2026-01-01T00:00:00Z',Date.parse('2026-01-01T00:00:01Z'))).toBe(false));
});
