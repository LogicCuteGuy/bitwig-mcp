package bitwigmcp;

import com.bitwig.extension.api.PlatformType;
import com.bitwig.extension.controller.AutoDetectionMidiPortNamesList;
import com.bitwig.extension.controller.ControllerExtension;
import com.bitwig.extension.controller.ControllerExtensionDefinition;
import com.bitwig.extension.controller.api.ControllerHost;

import java.util.UUID;

public class BitwigMcpDefinition extends ControllerExtensionDefinition {
    public String getName() { return "Bitwig MCP"; }
    public String getAuthor() { return "LogicCuteGuy"; }
    public String getVersion() { return "1.0.0"; }
    public UUID getId() { return UUID.fromString("6f1d2a8e-3c47-4b9a-9e2d-b1c0a7e45d31"); }
    public String getHardwareVendor() { return "LogicCuteGuy"; }
    public String getHardwareModel() { return "Bitwig MCP"; }
    public int getRequiredAPIVersion() { return 24; }
    public int getNumMidiInPorts() { return 0; }
    public int getNumMidiOutPorts() { return 0; }
    public void listAutoDetectionMidiPortNames(AutoDetectionMidiPortNamesList list, PlatformType platformType) {}
    public ControllerExtension createInstance(ControllerHost host) { return new BitwigMcpExtension(this, host); }
}
