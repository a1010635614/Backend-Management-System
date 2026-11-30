"""Release/backup schema compatibility; historical migrations remain immutable."""
CURRENT_SCHEMA = '0007'
RELEASE_SCHEMAS = ('0003', '0004', '0005', '0006', '0007')
DATABASE_SCHEMAS = ('0001', '0002', *RELEASE_SCHEMAS)
