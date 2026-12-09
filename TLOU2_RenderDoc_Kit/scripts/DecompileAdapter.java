import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionManager;
import java.io.FileWriter;
import java.io.PrintWriter;

public class DecompileAdapter extends GhidraScript {
    @Override
    public void run() throws Exception {
        Address base = currentProgram.getImageBase();
        FunctionManager fm = currentProgram.getFunctionManager();
        long[] targets = new long[] { 0x1574d80L };
        for (long off : targets) {
            Address addr = base.add(off);
            new DisassembleCommand(addr, null, true).applyTo(currentProgram, monitor);
            if (fm.getFunctionContaining(addr) == null) {
                new CreateFunctionCmd(addr).applyTo(currentProgram, monitor);
            }
        }
        DecompInterface ifc = new DecompInterface();
        ifc.openProgram(currentProgram);
        PrintWriter pw = new PrintWriter(new FileWriter("C:\\Users\\admin\\.gemini\\antigravity\\brain\\7d745a33-c4fe-42c1-929f-fe0c0d42f76a\\scratch\\ghidra_out.txt"));
        for (long off : targets) {
            Address addr = base.add(off);
            Function fn = fm.getFunctionContaining(addr);
            if (fn == null) {
                pw.println("=== No function at 0x" + Long.toHexString(off) + " ===");
                continue;
            }
            pw.println("=== Function " + fn.getName() + " at " + fn.getEntryPoint() + " ===");
            DecompileResults res = ifc.decompileFunction(fn, 30, monitor);
            if (res != null && res.decompileCompleted()) {
                pw.println(res.getDecompiledFunction().getC());
            } else {
                pw.println("Decompile failed");
            }
        }
        pw.close();
        ifc.dispose();
    }
}
