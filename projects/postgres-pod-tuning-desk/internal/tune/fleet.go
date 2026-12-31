package tune

// Fleet is invented sample data.
func Fleet() []Instance {
	def := Settings{SharedBuffersMB: 128, EffectiveCacheMB: 4096, WorkMemMB: 4, MaintenanceWorkMemMB: 64, MaxConnections: 100,
		MaxWALSizeMB: 1024, CheckpointTimeoutS: 300, RandomPageCost: 4, IOConcurrency: 1, VacuumScaleFactor: 0.2}
	busy := Settings{SharedBuffersMB: 4096, EffectiveCacheMB: 12288, WorkMemMB: 64, MaintenanceWorkMemMB: 1024, MaxConnections: 500,
		MaxWALSizeMB: 4096, CheckpointTimeoutS: 900, RandomPageCost: 1.1, IOConcurrency: 200, VacuumScaleFactor: 0.1}
	good := Settings{SharedBuffersMB: 2048, EffectiveCacheMB: 6144, WorkMemMB: 16, MaintenanceWorkMemMB: 512, MaxConnections: 100,
		MaxWALSizeMB: 4096, CheckpointTimeoutS: 900, RandomPageCost: 1.1, IOConcurrency: 200, VacuumScaleFactor: 0.05}
	return []Instance{
		{"orders-primary-0", 16384, 4, true, busy, Stats{420, 99.3, 40, 280, 12, 900, 3}},
		{"telemetry-ingest-0", 32768, 8, true, def, Stats{60, 93.8, 2600, 40, 210, 22000, 14}},
		{"billing-replica-1", 4096, 2, true, Settings{1024, 3072, 8, 256, 200, 2048, 900, 4, 1, 0.2}, Stats{35, 99.6, 5, 300, 4, 200, 2}},
		{"catalog-primary-0", 8192, 2, true, good, Stats{45, 99.8, 2, 500, 9, 300, 1}},
	}
}
