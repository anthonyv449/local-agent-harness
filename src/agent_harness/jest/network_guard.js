// Harness network guard for coding-task test runs (spec 004). Code run by Jest cannot open
// connections. Tests replace global.fetch with their own mocks, as the repository's tests do.
// This is not operating-system isolation: modules that bypass these entry points are not covered.
const blocked = () => {
  throw new Error('Network access is blocked by the agent harness.');
};
for (const name of ['http', 'https']) {
  const mod = require(name);
  mod.request = blocked;
  mod.get = blocked;
}
const net = require('net');
net.connect = blocked;
net.createConnection = blocked;
net.Socket.prototype.connect = blocked;
require('tls').connect = blocked;
global.fetch = () => Promise.reject(new Error('Network access is blocked by the agent harness.'));
