try {
  const response = await fetch(`http://127.0.0.1:${process.env.PORT || 8080}/health/ready`,
    { signal: AbortSignal.timeout(4000) });
  const result = await response.json();
  if (!response.ok || result.status !== 'ok') throw new Error('Service not ready');
} catch (error) {
  console.error(error.message);
  process.exit(1);
}
