'use strict';

const request = require('supertest');
const { app } = require('../src/index');

describe('Health endpoint', () => {
  it('GET /health returns 200 with ok status', async () => {
    const res = await request(app).get('/health');
    expect(res.status).toBe(200);
    expect(res.body.status).toBe('ok');
    expect(res.body.service).toBe('api-service');
  });
});

describe('Documents API', () => {
  it('POST /api/documents without file returns 400', async () => {
    const res = await request(app).post('/api/documents');
    expect(res.status).toBe(400);
    expect(res.body.error).toMatch(/No file uploaded/i);
  });

  it('POST /api/documents with unsupported file type returns 400', async () => {
    const res = await request(app)
      .post('/api/documents')
      .attach('document', Buffer.from('fake content'), {
        filename: 'test.exe',
        contentType: 'application/octet-stream',
      });
    expect(res.status).toBe(400);
  });

  it('GET /api/documents/:id with invalid UUID returns 400', async () => {
    const res = await request(app).get('/api/documents/not-a-uuid');
    expect(res.status).toBe(400);
    expect(res.body.error).toMatch(/Invalid document ID/i);
  });

  it('GET /api/documents/:id with valid UUID returns 200', async () => {
    const validUuid = '550e8400-e29b-41d4-a716-446655440000';
    const res = await request(app).get(`/api/documents/${validUuid}`);
    expect(res.status).toBe(200);
    expect(res.body.documentId).toBe(validUuid);
    expect(res.body.status).toBe('processing');
  });

  it('GET /metrics returns Prometheus metrics', async () => {
    const res = await request(app).get('/metrics');
    expect(res.status).toBe(200);
    expect(res.text).toMatch(/process_cpu_user_seconds_total/);
  });
});

describe('404 handler', () => {
  it('returns 404 for unknown routes', async () => {
    const res = await request(app).get('/unknown-route');
    expect(res.status).toBe(404);
  });
});
