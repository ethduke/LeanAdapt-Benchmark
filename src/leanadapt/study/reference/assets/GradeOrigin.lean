import Lean
set_option Elab.async false
set_option linter.all false
set_option maxHeartbeats 800000
namespace DecemberGrade
open Lean Elab Command
structure Job where
  body : String
  level : Nat
  blocked : List String
  allowed : List String
  deriving FromJson

partial def replaceHole (s term : Syntax) : Syntax :=
  if s.isIdent && s.getId == `decemberHole then term
  else s.modifyArgs (·.map (fun x => replaceHole x term))


-- Only the pinned Lean 4.33.1 macro paths may grant a one-step exception.
-- Submitted syntax always starts at .strict. A child cannot authorize a sibling.
inductive Origin where
  | strict | haveBind | binding | sequence | lift | rotation
  deriving BEq

def generated (s : Syntax) : Bool :=
  match s[0].getHeadInfo with
  | .synthetic .. => true
  | _ => false

def wrapper (s : Syntax) : Bool :=
  [`null, `Lean.Parser.Tactic.tacticSeq, `Lean.Parser.Tactic.tacticSeq1Indented,
    `Lean.Parser.Tactic.paren].contains s.getKind && generated s

def internalStep (o : Origin) (s : Syntax) : Bool :=
  generated s && match o with
    | .haveBind => s.getKind == `Lean.Parser.Tactic.focus || s.getKind == `Lean.Parser.Tactic.tacticRefine_lift_
    | .binding => s.getKind == `Lean.Parser.Tactic.tacticRefine_lift_
    | .sequence | .lift => s.getKind == `Lean.Parser.Tactic.focus
    | .rotation => s.getKind == `Lean.Parser.Tactic.rotateRight
    | .strict => false

-- Descend through the generated grouping syntax of
-- focus (refine no_implicit_lambda% ...; rotate_right), never into proof terms.
def nestedOrigin (o : Origin) (s : Syntax) : Origin :=
  if (o == .lift && internalStep o s) || (o == .rotation && wrapper s) then
    .rotation
  else .strict

def nextOrigin (o : Origin) (i : TacticInfo) : Origin := Id.run do
  let s := i.stx
  if (o == .binding || o == .haveBind) && internalStep o s &&
      i.elaborator == `Lean.Parser.Tactic._aux_Init_Tactics___macroRules_Lean_Parser_Tactic_tacticRefine_lift__1 then
    return .lift
  if nestedOrigin o s == .rotation then return .rotation
  if s.getKind == `Lean.Parser.Tactic.«tactic_<;>_» &&
      i.elaborator == `Lean.Parser.Tactic.«_aux_Init_Tactics___macroRules_Lean_Parser_Tactic_tactic_<;>__1» then
    if let .original .. := s[1].getHeadInfo then return .sequence
  if let .original .. := s[0].getHeadInfo then
    if (s.getKind == `Lean.Parser.Tactic.tacticHave__ &&
        i.elaborator == `Lean.Parser.Tactic._aux_Init_Tactics___macroRules_Lean_Parser_Tactic_tacticHave___1) then return .haveBind
    if
       (s.getKind == `Lean.Parser.Tactic.tacticLet__ &&
        i.elaborator == `Lean.Parser.Tactic._aux_Init_Tactics___macroRules_Lean_Parser_Tactic_tacticLet___1) ||
       (s.getKind == `Lean.Parser.Tactic.tacticSuffices_ &&
        i.elaborator == `Lean.Parser.Tactic._aux_Init_Tactics___macroRules_Lean_Parser_Tactic_tacticSuffices__1) then
      return .binding
  return .strict

partial def inspectSyntax (env : Environment) (s : Syntax) (level : Nat) (o : Origin := .strict) : Bool := Id.run do
  let some cat := (Parser.parserExtension.getState env).categories.find? `tactic | return false
  if cat.kinds.contains s.getKind then
    let manual := "apply_rfl with_reducible eq_refl ( rewrite try done exact apply intro intros rintro cases rcases induction constructor assumption rfl rw rwa subst subst_vars revert generalize refine refine' change have let show suffices calc specialize obtain rename_i left right exists use unfold funext trivial by_cases by_contra first all_goals any_goals case next skip contradiction injection split match ·".splitOn " "
    let auto := "simp simp_all simpa aesop grind tauto omega linarith nlinarith ring ring_nf norm_num decide exact? apply? positivity field_simp norm_cast push_cast ext fin_cases simp? triviality".splitOn " "
    let head := s[0].getAtomVal
    unless internalStep o s || s.getKind == `Lean.cdot || manual.contains head || s.getKind == `Lean.Parser.Tactic.«tactic_<;>_» ||
        (level == 0 && auto.contains head) do return false
  return s.getArgs.all (fun a => inspectSyntax env a level (nestedOrigin o s))

-- Inspect nested tactic expansions recorded by the elaborator as well as the submitted AST.
partial def expansionOK (env : Environment) (level : Nat) (o : Origin) : InfoTree → Bool
  | .context _ tree => expansionOK env level o tree
  | .node info children =>
    let (safe, child) := match info with
      | .ofTacticInfo i => (inspectSyntax env i.stx level o, nextOrigin o i)
      | _ => (true, Origin.strict)
    safe && children.toArray.all (expansionOK env level child)
  | .hole _ => false

partial def touches (env : Environment) (blocked todo : List Name) (seen : NameSet := {}) :
    Except String Bool := do
  match todo with
  | [] => return false
  | n :: ns =>
    if blocked.contains n then return true
    if seen.contains n then return ← touches env blocked ns seen
    let some ci := env.find? n | throw "missing dependency"
    return ← touches env blocked (ci.getUsedConstantsAsSet.toList ++ ns) (seen.insert n)

def grade (j : Job) (decl : Syntax) : CommandElabM String := do
  let .ok body := Parser.runParserCategory (← getEnv) `term j.body | return "parse"
  unless inspectSyntax (← getEnv) body j.level do return "tactic"
  let saved ← get
  let name := (← getCurrNamespace) ++ `candidate
  elabCommand (replaceHole decl (← `(term| sorry)))
  let some (.thmInfo goal) := (← getEnv).find? name | return "fixture"
  set saved
  modifyInfoState fun _ => { enabled := true }
  elabCommand (replaceHole decl body)
  if (← get).messages.hasErrors then return "compile"
  let env ← getEnv
  let some (.thmInfo th) := env.find? name | return "compile"
  let infos ← getInfoState
  if j.level > 0 then
    unless infos.trees.toArray.all (fun t => expansionOK env j.level .strict (t.substitute infos.assignment)) do
      return "tactic"
  unless th.type == goal.type do return "changed"
  let .ok ty := Kernel.check env {} th.value | return "kernel"
  let .ok true := Kernel.isDefEq env {} ty goal.type | return "kernel"
  let axioms ← liftCoreM (collectAxioms name)
  unless axioms.all (fun a => [`propext, `Quot.sound, `Classical.choice].contains a) do return "axiom"
  if j.level >= 2 then
    unless j.blocked.all (fun n => env.contains n.toName) do return "fixture"
    let .ok false := touches env (j.blocked.map String.toName) [name] | return "blocked"
  if j.level >= 3 then
    unless th.value.getUsedConstantsAsSet.toList.all (fun n => j.allowed.contains n.toString) do
      return "allowlist"
  return "accepted"

elab "#grade " idx:num decl:command : command => do
  let saved ← get
  let raw ← IO.FS.readFile s!"{idx.getNat}.json"
  let .ok j := Json.parse raw >>= (fromJson? (α := Job)) | throwError "invalid job"
  let result ← try grade j decl.raw catch _ => pure "compile"
  set saved
  IO.println s!"RESULT {idx.getNat} {result}"
end DecemberGrade
