# Inventor Nastran iLogic Automation API (IIA) - reference (from Autodesk help, NINCAD 2023 "iLogic Command Reference", read 2026-11-23)

Library: `C:\Program Files\Autodesk\Inventor Nastran 2027\In-CAD\System\NINIlogic.dll` (.NET 4.6.1), class `NINIlogic.InCadAddin`,
which calls `NINAutomation.dll`. Used from an Inventor iLogic rule (VB):

```vb
AddReference "NINIlogic"
Sub Main()
    iLogicVb.RunExternalRule("IlogicExtRule_EnterInCADEnv")   ' in ...\In-CAD\System\iLogic, switches to the Nastran environment
    Dim AddinObj As New NINIlogic.InCadAddin
    i = AddinObj.Run(strCmd)          ' every command is one XML string
    iLogicVb.UpdateWhenDone = True
End Sub
```
Main rule (required) sets `oIlogic.FileOptions.ExternalRuleDirectories = {"...\In-CAD\System\iLogic"}` and
`oIlogic.FileOptions.AddinDirectory = "...\In-CAD\System"`.
Other members: `IsAnalysisRunning_()`, `IsResultsLoadingComplete_()`, `GetResultMaxTotalDisplacement_(str, bValid)`,
`GetContextID(ctx)`, `GetNastranEntityParams(refKeyString, geomID, geomType, compName)` (face/edge/vertex -> Nastran GeometryID).
Units in brackets in the strings ([m], [Pa], [N], [kg/m^3], [rad]). Decimal symbol must match Windows (this PC: comma!) - Autodesk KB.

## Commands (XML, "" = escaped quote inside a VB string)
- `<NewMaterial Name="" ID="" Type="0" IdealisationIDList="" DENS="7850[kg/m^3]" GE="0" REFT="[K]" EX="2.1e11[Pa]" GXY="[Pa]" NUXY="0.3" ALPX="[/K]" SIGXT="[Pa]" SIGXC="[Pa]" SIGYLD="[Pa]" C="[J/(kg K)]" KX="[W/m K]" FailureTheory_Type="1" HasConductivityTable="0" HasYoungsModulusTable="0" NonLinearType="0" ... HasPPFA="0"` (Type 0 isotropic)
- `<NewIdealization Name="Solid 1" ID="1" Type="2" AddToFEModel="1" Color="11087083" CoordinateSystemID="0" MaterialID="1" EntitiesCount="0"/>` (2 solid, 1 shell + Thickness, 0 line)
- `<MeshModel AnalysisID="1" HasContiniousMeshing="0" HasMeshTable="0" ElementSize="0.02[m]" Tolerance="...[m]" ElementOrder="3" HasRefinmentRatio="1" RefinmentRatio="" MinTriangleAngle="[rad]" MaxTriangleAngle="[rad]" MaxElementGrowthRate="" SuppressShortFeature="" MinFeatureAngle="[rad]" HasProjectMidsideNodes="0"/>` (order 2 linear, 3 parabolic)
- `<GenerateMesh/>`
- `<Load Name="" ID="" Type="2" SubType="0" EntitiesCount="n" Subcases="1" ArrowLength="50" ArrowColor="65280" DisplayDensity="4" Direction="0|1" CoordinateSystemID="0" Display="1" Fx="..[N]" Fy="" Fz="" HasVariableLoad="0" ...><Entity1 GeometryType="2" GeometryID="<face id>" ComponentName="<part>"/>...</Load>`
  Types: 0 force, 1 moment, 2 pressure, 3 gravity, 16 distributed, 17 remote force, 18 bearing. Direction 0 components, 1 normal to surface, 2 geometric entity. GeometryType 0 vertex, 1 edge, 2 face. (Pressure magnitude attribute name not shown in the docs - read it from a GUI-made load.)
- `<Constraint Name="" ID="" Type="0" CoordinateSystemID="0" Tx="1" Ty="1" Tz="1" Rx="0" Ry="0" Rz="0" EntitiesCount="n" ArrowLength="50" ArrowColor="14803200" DisplayDensity="4" SubcaseCount="1" Subcases="1"><Entity1 GeometryType="2" GeometryID="13" ComponentName=""/>...</Constraint>` (1 = fixed, 0 = free)
- `<NewSubcase Name="" ID="" AnalysisID="1" IncludedLoads="1;2" IncludedConstraints="1"/>`, `<NewAnalysis Name="" ID="2" Type="0"/>`
- `<RunAnalysis/>`, `<Contour ID="1"/>`, Delete*: `<DeleteLoad ...>`, `<DeleteConstraint ...>`, `<DeleteMaterial ...>`, `<DeleteIdealization ...>`, `<DeleteSubcase ...>`, `<DeleteAnalysis ...>`
NOT covered by the API: surface contacts, connectors (bolts with preload), results probes/values (only max total displacement), plot images.
Those are done in the Nastran GUI (screen control) or by writing the solver deck.

## Verified on this PC 2026-11-23 (Inventor + Inventor Nastran 2027, via inventor_nastran_mcp)
- Numbers in the XML MUST use the Windows decimal symbol (here ','): `EX="2,1e11[Pa]"` -> 2.1e12 dyn/cm2 OK;
  `EX="2.1e11[Pa]"` -> E = 20 (silently wrong!). Integers are safe either way.
- Pressure magnitude attribute = `Magnitude` (`<Load ... Type="2" Direction="1" Magnitude="100000[Pa]">`), verified:
  PLOAD4 = 1.0E6 dyn/cm2 = 0.1 MPa.
- `<NewIdealization>` coordinate attribute is spelled `CoodinateSystemID` (sic). With the documented
  `CoordinateSystemID` the PSOLID gets CORDM -2111111111 -> FATAL T2017.
- Default analysis already has material "Generic" (ID 1) + idealization "Solid 1": give own items IDs >= 101,
  otherwise the deck can pick up Generic (E = 1000).
- Adding an idealization pops "...Parts containing multiple Idealizations..." (OK = replace) - modal dialog.
- `GetContextID` returns -1 until the model has an idealization/mesh; afterwards a valid context (e.g. 9).
  Key: `face.GetReferenceKey(key, ctx)` -> `ReferenceKeyManager.KeyToString` -> `GetNastranEntityParams` gives
  GeometryID 1..n, type 2, component "Part 1".
- `<GenerateMesh/>` returns immediately; `<RunAnalysis/>` blocks until the solve ends (~50 s for 4.5k tets incl.
  start-up) and pops "Nastran Solution Complete/Failed." (OK). `<Contour ID="1"/>` shows SOLID VON MISES.
- `GetResultMaxTotalDisplacement_` throws SEHException (2027) - use results files. `<GenerateNasFile/>`,
  `<LoadResults Subcase="1"/>` -> Run returns -1 (not dispatched).
- Files: `<part folder>\<part name>\InCAD\FEA\<random>.nas/.OUT/.LOG/.FNO/_err.json`. Deck units PARAM,UNITS,CM
  (cgs: cm, dyn/cm2 = Ba; 1 MPa = 1e7 Ba). Output requests are PLOT only (no tables in .OUT).
- Running Nastran.exe from a stripped environment (MCP SDK default env) fails with S1121 INVALID LICENSE
  because PROGRAMDATA/SYSTEMDRIVE are missing (scratch dir under ProgramData).
- iLogic security: rules with `AddReference "NINIlogic"` trigger "Security Alert" unless trusted / inspection off.
  Helper Subs/Dims must come AFTER `Sub Main` in a rule (else "Statement is not valid in a namespace").
- Undocumented XML handlers present in NINAutomation.dll: `<Connector>` (BoltType, BoltDia, Preload, TorqueCoeff,
  HeadWasherHeight, NutWasherHeight, UsefulLength, BoltHeadSurface, NutSurface, ThreadSurface, ConnectorGeometry,
  ConGeo1_*/ConGeo2_*, RigidBodyType, DependantEntities, IndependantPoint), `<SurfaceContact>` (ContactType,
  Regions/Master/Slave, SurfaceType, PenetrationType, CoefficientOfFriction, MaxActivationDistance,
  PenetrationSurfaceOffset, StifnessFactor ...), `<Analysis>` edit (OutputOptions, TypeNodalOutputRequest,
  LargeDisplacements, ContactType, ContactTolerance ...). Results of testing them: see HANDOVER.md.
