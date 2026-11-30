"""Publication artifacts with every independent run visible, no inferred CI."""
def plot_distributions(rows,cases,output,policies=('RR','PRIORITY')):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    specs=[('mean_worker_waiting_time','waiting','Mean worker waiting'),
           ('mean_worker_turnaround_time','turnaround','Mean worker turnaround'),
           ('max_worker_ready_wait_time','max-ready-wait','Maximum ready interval'),
           ('mean_worker_wake_delay_time','wake-delay','Mean observed WAKE to RUN')]
    colors={'RR':'#377eb8','PRIORITY':'#e08022','AGING':'#3c8d60'}
    for metric,name,title in specs:
        fig,ax=plt.subplots(figsize=(15 if len(policies)>2 else 11,5))
        labels=[];positions=[];data=[]
        for i,case in enumerate(cases):
            for j,policy in enumerate(policies):
                pos=(len(policies)+1)*i+j;positions.append(pos)
                values=[r[metric]/1e6 for r in rows if r['case']==case['name'] and
                        r['policy']==policy and r[metric] is not None]
                data.append(values);labels.append(f"{case['name']}\n{policy}\nn={len(values)}")
                jitter=[(k-(len(values)-1)/2)*.045 for k in range(len(values))]
                ax.scatter([pos+x for x in jitter],values,color=colors[policy],s=28,zorder=3)
        populated=[(p,d) for p,d in zip(positions,data) if d]
        if populated:
            ax.boxplot([d for _,d in populated],positions=[p for p,_ in populated],widths=.55,
                       showfliers=False,medianprops={'color':'black'},manage_ticks=False)
        ax.set_xticks(positions,labels,fontsize=8)
        ax.set_ylabel('RISC-V time CSR counts / 1,000,000 (not seconds)')
        ax.set_title(title+' | CPUS=1 | points = independent QEMU runs')
        ax.grid(axis='y',alpha=.25);fig.tight_layout()
        for ext in ('png','svg'):fig.savefig(output/(name+'-distribution.'+ext),bbox_inches='tight')
        plt.close(fig)
