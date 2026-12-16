export const API=import.meta.env.VITE_API_BASE_URL||(import.meta.env.DEV?'http://localhost:8000/api/v1':'/api/v1');
export const TELEMETRY_WS_BASE=import.meta.env.VITE_TELEMETRY_WS_BASE_URL||(import.meta.env.DEV?'ws://localhost:8000/api/v1/ws/telemetry':`${window.location.protocol==='https:'?'wss:':'ws:'}//${window.location.host}/api/v1/ws/telemetry`);
export type Machine={machine_id:string;name:string;machine_type:string;is_active:boolean;created_at:string};
export type Device={device_id:string;machine_id:string;name:string;source:string;status:string;is_active:boolean;created_at:string};
export type Session={session_id:string;machine_id:string;device_id:string;status:string;interval_seconds:number;elapsed_seconds:number;operating:SimOperating;health:SimHealth;perturbations:SimPerturbations;validation_status:string;model_evidence:boolean};
export type SimOperating={load_pct:number;speed_pct:number;cooling_efficiency_pct:number};
export type SimHealth={imbalance_severity_pct:number;degradation_pct:number;thermal_stress_pct:number};
export type SimPerturbations={noise_pct:number;drift_pct:number;missing_sample_pct:number;dropout_sensor:string|null};
export async function request<T>(path:string, init?:RequestInit):Promise<T>{
  const response=await fetch(`${API}${path}`,{...init,headers:{'Content-Type':'application/json',...(init?.headers||{})}});
  if(!response.ok){let message=`HTTP ${response.status}`;try{const body=await response.json();message=body.detail||message}catch{}throw new Error(message)}
  if(response.status===204)return undefined as T;
  return response.json();
}

export type Incident={incident_id:string;machine_id:string;title:string;description:string;severity:'low'|'medium'|'high'|'critical';status:'open'|'acknowledged'|'resolved';source:string;evidence:Record<string,unknown>;actions:{action:string;actor:string;timestamp:string}[];audit_log:{event:string;actor:string;detail:string;timestamp:string}[];created_at:string;updated_at:string;acknowledged_at:string|null;resolved_at:string|null};
export type ResearchModel={model_id:string;version:string;status:string;domain:string;task:string;target_unit:string;target_cap_cycles:number;artifact_available:boolean;validation_metrics:{mae:number;rmse:number;engines:number;observations:number};official_test_metrics:{mae:number;rmse:number;engines:number};compatibility:{machine_telemetry_inference:boolean;reason:string}};
export type RulMetrics={mae:number;rmse:number;engines?:number;observations?:number};
export type ResearchExperimentResult={task:string;model_id:string;domain:string;dataset:string;status:string;scope:string;training:{estimator:string;fit_rows:number;train_engines:number;learning_rate:number;max_iter:number;max_leaf_nodes:number;l2_regularization:number};split:{strategy:string;validation_fraction:number;seed:number;validation_engine_ids:number[];training_engine_ids:number[];validation_observed_fractions:number[]};validation_metrics:RulMetrics&{constant_median_baseline:RulMetrics};official_test_metrics:RulMetrics;provenance:{protocol_path:string;protocol_sha256:string;dataset_checksums:Record<string,string>;model_artifact_modified:boolean}};
export type ResearchRobustnessResult={task:string;model_id:string;dataset:string;scope:string;seed:number;engines:number;baseline_metrics:RulMetrics;scenarios:{name:string;perturbation:string;level:number;mae:number;rmse:number;delta_mae:number;delta_rmse:number}[];provenance:{dataset_checksums:Record<string,string>;model_artifact_sha256:string;sensor_feature_count:number;method:string}};
export type ResearchRunCheck={name:string;status:'pending'|'running'|'passed'|'failed';mae?:number;rmse?:number;delta_mae?:number;delta_rmse?:number};
export type ResearchRunProgress={percent:number;stage:string;checks:ResearchRunCheck[]};
export type ResearchExperimentRun={run_id:string;run_type:'experiment';created_at:string;status:'queued'|'running'|'completed'|'failed';progress:ResearchRunProgress|null;error:string|null;result:ResearchExperimentResult|null};
export type ResearchRobustnessRun={run_id:string;run_type:'robustness';created_at:string;status:'queued'|'running'|'completed'|'failed';progress:ResearchRunProgress|null;error:string|null;result:ResearchRobustnessResult|null};
