// Operator-written reference test for the books-store-test task. Used only to check the grader.
import { useBookStore } from '../store/useBookStore';

const initial = { books: [], currentIndex: 0, error: false, empty: false };

beforeEach(() => {
  useBookStore.setState(initial);
  global.fetch = jest.fn();
});

afterEach(() => {
  jest.resetAllMocks();
});

const load = () => useBookStore.getState().loadBooks();

test('requests /books with credentials', async () => {
  fetch.mockResolvedValue({ status: 200, ok: true, json: () => Promise.resolve([]) });
  await load();
  expect(fetch).toHaveBeenCalledWith('/books', { credentials: 'include' });
});

test('a 204 response marks the list empty', async () => {
  fetch.mockResolvedValue({ status: 204, ok: true });
  await load();
  expect(useBookStore.getState().empty).toBe(true);
  expect(useBookStore.getState().error).toBe(false);
});

test('an error status sets error', async () => {
  fetch.mockResolvedValue({ status: 500, ok: false });
  await load();
  expect(useBookStore.getState().error).toBe(true);
});

test('a successful response stores the books and resets the index', async () => {
  useBookStore.setState({ currentIndex: 2 });
  const books = [{ id: 1 }, { id: 2 }];
  fetch.mockResolvedValue({ status: 200, ok: true, json: () => Promise.resolve(books) });
  await load();
  expect(useBookStore.getState().books).toEqual(books);
  expect(useBookStore.getState().currentIndex).toBe(0);
});

test('a failed request sets error', async () => {
  fetch.mockRejectedValue(new Error('offline'));
  await load();
  expect(useBookStore.getState().error).toBe(true);
});
