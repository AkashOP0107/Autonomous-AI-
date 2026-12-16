from pysnmp.entity import engine, config
from pysnmp.entity.rfc3413 import cmdrsp, context
from pysnmp.carrier.asyncio.dgram import udp
from pysnmp.proto.api import v2c

# Create SNMP engine
snmpEngine = engine.SnmpEngine()

# Configure UDP transport
config.add_transport(
    snmpEngine,
    udp.DOMAIN_NAME,
    udp.UdpTransport().open_server_mode(("127.0.0.1", 1161))
)

# Configure SNMPv2c
config.add_v1_system(snmpEngine, "my-area", "public")

# Configure read access
config.add_vacm_user(
    snmpEngine,
    2,
    "my-area",
    "noAuthNoPriv",
    (1, 3, 6)
)

# Create SNMP context
snmpContext = context.SnmpContext(snmpEngine)

# Register a test MIB object
mibBuilder = snmpContext.get_mib_instrum().get_mib_builder()

MibScalar, MibScalarInstance = mibBuilder.import_symbols(
    "SNMPv2-SMI",
    "MibScalar",
    "MibScalarInstance"
)

class TestMetric(MibScalarInstance):

    def getValue(self, name, **context):
        return self.getSyntax().clone(75)


mibBuilder.export_symbols(
    "__TEST_MIB",
    MibScalar(
        (1, 3, 6, 5, 1),
        v2c.Integer32()
    ),
    TestMetric(
        (1, 3, 6, 5, 1),
        (0,),
        v2c.Integer32(75)
    )
)

# Register SNMP responders
cmdrsp.GetCommandResponder(snmpEngine, snmpContext)
cmdrsp.NextCommandResponder(snmpEngine, snmpContext)
cmdrsp.BulkCommandResponder(snmpEngine, snmpContext)

# Start dispatcher
snmpEngine.transport_dispatcher.job_started(1)

print("Test SNMP Agent started")
print("Address: 127.0.0.1:1161")
print("Community: public")

try:
    snmpEngine.open_dispatcher()
except KeyboardInterrupt:
    print("Stopping agent...")
finally:
    snmpEngine.close_dispatcher()