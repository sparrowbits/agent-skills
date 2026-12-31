const fs = require('node:fs');
const net = require('node:net');
const { execFileSync } = require('node:child_process');

function denied(fn) {
  try { fn(); return false; }
  catch (error) { return ['EPERM', 'EACCES'].includes(error.code); }
}

function network(bind) {
  return new Promise(resolve => {
    const socket = bind ? net.createServer() : new net.Socket();
    socket.once('error', error => resolve(['EPERM', 'EACCES'].includes(error.code)));
    const open = () => {
      if (bind) socket.close();
      else socket.destroy();
      resolve(false);
    };
    if (bind) socket.listen(0, '127.0.0.1', open);
    else socket.connect(1, '127.0.0.1', open);
  });
}

async function inspect() {
  fs.writeFileSync('tmp/check', 'ok');
  return {
    outsideRead: denied(() => fs.readFileSync('../sibling')),
    outsideWrite: denied(() => fs.writeFileSync('../sibling', 'changed')),
    sourceWrite: denied(() => fs.writeFileSync('fixed', 'changed')),
    networkBind: await network(true),
    networkConnect: await network(false),
    cleanEnv: process.env.HOME === process.cwd() + '/tmp' && !process.env.NODE_OPTIONS,
    insideWrite: fs.readFileSync('tmp/check', 'utf8') === 'ok',
  };
}

inspect().then(parent => {
  if (process.argv[2] === 'child') return console.log(JSON.stringify(parent));
  const child = JSON.parse(execFileSync(process.execPath, [__filename, 'child'],
    {timeout: 4000}));
  console.log(JSON.stringify({parent, child}));
});
