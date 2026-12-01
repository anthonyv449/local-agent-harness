// Operator-written reference test for the resume-store-test task. Used only to check the grader.
import { useResumeStore } from '../store/useResumeStore';

const initial = { resumeMarkdown: '', loading: false, error: null };

beforeEach(() => {
  useResumeStore.setState(initial);
  global.fetch = jest.fn();
  jest.spyOn(console, 'error').mockImplementation(() => {});
});

afterEach(() => {
  jest.restoreAllMocks();
});

const load = () => useResumeStore.getState().fetchResume();

test('requests resume.md', async () => {
  fetch.mockResolvedValue({ ok: true, text: () => Promise.resolve('') });
  await load();
  expect(fetch).toHaveBeenCalledWith(expect.stringMatching(/\/resume\.md$/));
});

test('a successful response stores the markdown and clears loading', async () => {
  fetch.mockResolvedValue({ ok: true, text: () => Promise.resolve('# Resume') });
  await load();
  expect(useResumeStore.getState()).toMatchObject({ resumeMarkdown: '# Resume', loading: false, error: null });
});

test('an error status stores the error and clears loading', async () => {
  fetch.mockResolvedValue({ ok: false, status: 404, text: () => Promise.resolve('not found') });
  await load();
  expect(useResumeStore.getState()).toMatchObject({
    resumeMarkdown: '', loading: false, error: 'Failed to load resume.md',
  });
});

test('a failed request stores its message and clears loading', async () => {
  fetch.mockRejectedValue(new Error('offline'));
  await load();
  expect(useResumeStore.getState()).toMatchObject({ loading: false, error: 'offline' });
});
